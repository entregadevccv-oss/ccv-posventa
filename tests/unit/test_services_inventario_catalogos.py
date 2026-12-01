"""
tests/unit/test_services_inventario_catalogos.py

WHY: Tests de CatalogoInventarioService — genérico sobre los 5 modelos de
     maestros de inventario (Marca/Línea/Tipo/Categoría/Unidad de Medida),
     parametrizado con pytest.mark.parametrize para no repetir el mismo
     test 5 veces.
"""

from __future__ import annotations

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.inventario_catalogos import (
    CategoriaProducto, LineaProducto, MarcaProducto, TipoProducto, UnidadMedida,
)
from src.services.inventario_catalogos import CatalogoInventarioService

MODELOS = [MarcaProducto, LineaProducto, TipoProducto, CategoriaProducto, UnidadMedida]


@pytest.mark.asyncio
@pytest.mark.parametrize("model", MODELOS)
async def test_crear_y_listar(test_session: AsyncSession, model):
    await CatalogoInventarioService.crear(test_session, model, "Aceites")
    items = await CatalogoInventarioService.listar(test_session, model)
    assert [i.nombre for i in items] == ["Aceites"]


@pytest.mark.asyncio
@pytest.mark.parametrize("model", MODELOS)
async def test_crear_duplicado_case_insensitive_rechaza(test_session: AsyncSession, model):
    await CatalogoInventarioService.crear(test_session, model, "Frenos")
    with pytest.raises(ValueError, match="ya existe"):
        await CatalogoInventarioService.crear(test_session, model, "  frenos  ")


@pytest.mark.asyncio
@pytest.mark.parametrize("model", MODELOS)
async def test_listar_solo_activos_por_defecto(test_session: AsyncSession, model):
    item = await CatalogoInventarioService.crear(test_session, model, "Descontinuado")
    await CatalogoInventarioService.actualizar(test_session, model, item.id, activo=False)

    activos = await CatalogoInventarioService.listar(test_session, model)
    todos = await CatalogoInventarioService.listar(test_session, model, solo_activos=False)

    assert activos == []
    assert len(todos) == 1
    assert todos[0].activo is False


@pytest.mark.asyncio
@pytest.mark.parametrize("model", MODELOS)
async def test_actualizar_renombra_y_valida_unicidad(test_session: AsyncSession, model):
    a = await CatalogoInventarioService.crear(test_session, model, "Original A")
    b = await CatalogoInventarioService.crear(test_session, model, "Original B")

    renombrado = await CatalogoInventarioService.actualizar(test_session, model, a.id, nombre="Renombrado")
    assert renombrado.nombre == "Renombrado"

    with pytest.raises(ValueError, match="ya existe"):
        await CatalogoInventarioService.actualizar(test_session, model, a.id, nombre="original b")

    # renombrar a su propio nombre actual (mismo id) no debe fallar
    sin_cambio = await CatalogoInventarioService.actualizar(test_session, model, b.id, nombre="Original B")
    assert sin_cambio.nombre == "Original B"


@pytest.mark.asyncio
@pytest.mark.parametrize("model", MODELOS)
async def test_actualizar_inexistente_retorna_none(test_session: AsyncSession, model):
    import uuid
    resultado = await CatalogoInventarioService.actualizar(test_session, model, uuid.uuid4(), nombre="X")
    assert resultado is None


# ---------------------------------------------------------------------------
# Carga masiva por CSV (exportar/parsear/importar) — pedido explícito del
# usuario, ago 2026: exportar e importar todos los maestros parametrizables
# desde Parametrización, un CSV por catálogo.
# ---------------------------------------------------------------------------

class TestExportarCsv:
    def test_exportar_incluye_encabezado_y_columna_activo(self):
        marca = MarcaProducto(nombre="Bosch", activo=True)
        inactiva = MarcaProducto(nombre="Descontinuada", activo=False)
        texto = CatalogoInventarioService.exportar_csv([marca, inactiva])
        lineas = texto.strip().splitlines()
        assert lineas[0] == "nombre;activo"
        assert lineas[1] == "Bosch;si"
        assert lineas[2] == "Descontinuada;no"

    def test_exportar_lista_vacia_solo_encabezado(self):
        texto = CatalogoInventarioService.exportar_csv([])
        assert texto.strip() == "nombre;activo"


class TestParsearCsv:
    def test_columna_nombre_faltante_lanza_error(self):
        with pytest.raises(ValueError, match="columna 'nombre'"):
            CatalogoInventarioService.parsear_csv("otra_columna;activo\nX;si\n")

    def test_encabezados_case_insensitive(self):
        """Un usuario editando en Excel puede capitalizar 'Nombre'/'Activo'."""
        filas = CatalogoInventarioService.parsear_csv("Nombre;Activo\nBosch;Si\n")
        assert filas == [{"nombre": "Bosch", "activo": True}]

    def test_columna_activo_es_opcional_default_true(self):
        filas = CatalogoInventarioService.parsear_csv("nombre\nBosch\n")
        assert filas == [{"nombre": "Bosch", "activo": True}]

    @pytest.mark.parametrize("valor", ["no", "No", "NO", "false", "0", "inactivo"])
    def test_valores_reconocidos_como_inactivo(self, valor: str):
        filas = CatalogoInventarioService.parsear_csv(f"nombre;activo\nBosch;{valor}\n")
        assert filas[0]["activo"] is False

    def test_nombre_con_espacios_se_recorta(self):
        filas = CatalogoInventarioService.parsear_csv("nombre;activo\n  Bosch  ;si\n")
        assert filas[0]["nombre"] == "Bosch"

    def test_fila_sin_nombre_queda_vacia_no_lanza_error(self):
        """La validación de fila vacía vive en importar_csv(), no acá."""
        filas = CatalogoInventarioService.parsear_csv("nombre;activo\n;si\n")
        assert filas == [{"nombre": "", "activo": True}]


class TestImportarCsv:
    @pytest.mark.asyncio
    @pytest.mark.parametrize("model", MODELOS)
    async def test_crea_filas_nuevas(self, test_session: AsyncSession, model):
        texto = "nombre;activo\nBosch;si\nMann;no\n"
        creados, omitidos = await CatalogoInventarioService.importar_csv(test_session, model, texto)

        assert creados == 2
        assert omitidos == []
        items = await CatalogoInventarioService.listar(test_session, model, solo_activos=False)
        por_nombre = {i.nombre: i.activo for i in items}
        assert por_nombre == {"Bosch": True, "Mann": False}

    @pytest.mark.asyncio
    @pytest.mark.parametrize("model", MODELOS)
    async def test_duplicado_se_omite_y_no_pisa_el_existente(self, test_session: AsyncSession, model):
        """RN acordada con el usuario: omitir y reportar, nunca duplicar ni
        sobrescribir — un CSV desactualizado no debe reactivar por accidente
        un maestro que un admin desactivó a propósito."""
        existente = await CatalogoInventarioService.crear(test_session, model, "Bosch")
        await CatalogoInventarioService.actualizar(test_session, model, existente.id, activo=False)

        texto = "nombre;activo\nbosch;si\n"  # mismo nombre, distinta capitalización, activo=si
        creados, omitidos = await CatalogoInventarioService.importar_csv(test_session, model, texto)

        assert creados == 0
        assert len(omitidos) == 1
        assert omitidos[0]["motivo"] == "ya existe en este catálogo"
        items = await CatalogoInventarioService.listar(test_session, model, solo_activos=False)
        assert len(items) == 1
        assert items[0].activo is False  # sigue inactivo, el CSV no lo reactivó

    @pytest.mark.asyncio
    @pytest.mark.parametrize("model", MODELOS)
    async def test_fila_con_nombre_vacio_se_omite(self, test_session: AsyncSession, model):
        texto = "nombre;activo\n;si\nBosch;si\n"
        creados, omitidos = await CatalogoInventarioService.importar_csv(test_session, model, texto)

        assert creados == 1
        assert len(omitidos) == 1
        assert omitidos[0]["motivo"] == "nombre vacío"
        assert omitidos[0]["fila"] == 2  # fila 1 = encabezado

    @pytest.mark.asyncio
    @pytest.mark.parametrize("model", MODELOS)
    async def test_sin_columna_nombre_lanza_value_error(self, test_session: AsyncSession, model):
        with pytest.raises(ValueError, match="columna 'nombre'"):
            await CatalogoInventarioService.importar_csv(test_session, model, "otra;cosa\n1;2\n")
