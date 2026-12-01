import { useState } from 'react'
import { useMutation } from '@tanstack/react-query'
import { Bot, Send, Loader2, Sparkles, UserCheck, Calculator, Wrench, ArrowRight } from 'lucide-react'
import api from '../lib/api'

interface MensajeChat {
  role: 'user' | 'assistant'
  content: string
  agent?: string
  timestamp: Date
}

const SUGERENCIAS = [
  { texto: 'Interpreta: "Hola, necesito agendar cita para cambio de aceite"', icono: UserCheck },
  { texto: 'El cliente reporta que el carro vibra al frenar y hace un ruido metálico', icono: Wrench },
  { texto: 'Valida un descuento del 15% sobre un servicio de $450,000 COP', icono: Calculator },
  { texto: 'Cotiza cambio de pastillas de freno + discos para Toyota Hilux 2022', icono: Calculator },
  { texto: 'Inspección visual de vehículo al ingreso: Ford Ranger 2019 con 78,000 km', icono: Wrench },
  { texto: 'Diagnóstico complementario: ya cambié pastillas pero sigue vibrando al frenar', icono: Wrench },
]

const AGENTE_COLORS: Record<string, string> = {
  'claude-sonnet': 'badge-info',
  'minimax-m2.7': 'badge-warning',
}

export default function AsistenteIA() {
  const [mensajes, setMensajes] = useState<MensajeChat[]>([])
  const [input, setInput] = useState('')

  const clienteMutation = useMutation({
    mutationFn: (mensaje: string) => api.post('/ai/cliente/interpretar', {
      mensaje,
      canal: 'web',
      historial_contexto: mensajes.slice(-4).map(m => m.content),
    }),
    onSuccess: (res: any) => {
      const data = res.data.data
      const agent = data.analisis?.agent_used
      const content = [
        `**Intención detectada:** ${data.intencion || 'general'}`,
        `**Sentimiento:** ${data.sentimiento || 'neutral'}`,
        data.requiere_respuesta_urgente ? '**⚠️ Requiere respuesta urgente**' : '',
        '',
        data.analisis?.content || 'Sin respuesta del agente.',
      ].filter(Boolean).join('\n')
      setMensajes(m => [...m, { role: 'assistant', content, agent, timestamp: new Date() }])
    },
  })

  const comercialMutation = useMutation({
    mutationFn: (params: { subtotal: number; descuento_solicitado: number; motivo: string }) =>
      api.post('/ai/comercial/descuentos', params),
    onSuccess: (res: any, variables: any) => {
      const data = res.data.data
      const agent = data.analisis?.agent_used
      const aprobado = data.aprobado ? 'APROBADO' : 'RECHAZADO'
      const icono = data.aprobado ? '✅' : '❌'
      const gerente = data.requiere_autorizacion_gerente ? '\n**⚠️ Requiere autorización del gerente**' : ''
      const content = [
        `**${icono} Descuento ${aprobado}**`,
        `Descuento solicitado: ${variables.descuento_solicitado}%`,
        `Descuento final: ${data.descuento_final}%`,
        `**Justificación:** ${data.justificacion}`,
        gerente,
        '',
        data.analisis?.content || '',
      ].filter(Boolean).join('\n')
      setMensajes(m => [...m, { role: 'assistant', content, agent, timestamp: new Date() }])
    },
  })

  const diagnosticoMutation = useMutation({
    mutationFn: (sintomas: string) => api.post('/ai/diagnostico', {
      vehiculo_id: '00000000-0000-0000-0000-000000000000',
      sintomas,
      urgencia: 'normal',
    }),
    onSuccess: (res: any) => {
      const data = res.data.data
      const agent = data.diagnostico?.agent_used
      const content = [
        '**Pasos de diagnóstico sugeridos:**',
        ...(data.pasos_recomendados || []).map((p: string) => `• ${p}`),
        data.herramientas_necesarias?.length
          ? `\n**Herramientas:** ${data.herramientas_necesarias.join(', ')}` : '',
        `**Nivel de urgencia:** ${data.nivel_urgencia || 'normal'}`,
        '',
        data.diagnostico?.content || '',
      ].filter(Boolean).join('\n')
      setMensajes(m => [...m, { role: 'assistant', content, agent, timestamp: new Date() }])
    },
  })

  const recepcionMutation = useMutation({
    mutationFn: (params: { descripcion_cliente: string; vehiculo_id?: string; tipo_visita: string }) =>
      api.post('/ai/cliente/recepcion', params),
    onSuccess: (res: any) => {
      const data = res.data.data
      const agent = data.analisis?.agent_used
      const urgencia = data.nivel_urgencia ? `**Nivel de urgencia:** ${data.nivel_urgencia}` : ''
      const content = [
        '**Síntomas estructurados para el mecánico:**',
        ...(data.sintomas_estructurados || []).map((s: string) => `• ${s}`),
        data.servicios_sugeridos?.length
          ? `\n**Servicios sugeridos:** ${data.servicios_sugeridos.join(', ')}` : '',
        data.preguntas_adicionales?.length
          ? `\n**Preguntas adicionales:**\n${data.preguntas_adicionales.map((p: string) => `• ${p}`).join('\n')}` : '',
        urgencia ? `\n${urgencia}` : '',
        '',
        data.analisis?.content || '',
      ].filter(Boolean).join('\n')
      setMensajes(m => [...m, { role: 'assistant', content, agent, timestamp: new Date() }])
    },
  })

  const cotizarMutation = useMutation({
    mutationFn: (params: { orden_id?: string; diagnosticos: string[]; repuestos_ids: string[]; servicios_ids: string[] }) =>
      api.post('/ai/comercial/cotizar', params),
    onSuccess: (res: any) => {
      const data = res.data.data
      const agent = data.analisis?.agent_used
      const lineas = (data.lineas || []).map((l: any) =>
        `• ${l.concepto} (${l.tipo}): $${l.subtotal.toLocaleString()}${l.nota ? ` — ${l.nota}` : ''}`
      ).join('\n')
      const content = [
        '**Presupuesto generado:**',
        lineas,
        `\n**Subtotal:** $${data.subtotal?.toLocaleString()}`,
        data.descuento_aplicado > 0 ? `**Descuento:** ${data.descuento_aplicado}%` : '',
        `**Total:** $${data.total?.toLocaleString()}`,
        `**Tiempo estimado:** ${data.tiempo_estimado_horas}h`,
        data.fecha_probable_entrega ? `**Entrega probable:** ${data.fecha_probable_entrega}` : '',
        data.condiciones?.length ? `\n**Condiciones:**\n${data.condiciones.map((c: string) => `• ${c}`).join('\n')}` : '',
        '',
        data.analisis?.content || '',
      ].filter(Boolean).join('\n')
      setMensajes(m => [...m, { role: 'assistant', content, agent, timestamp: new Date() }])
    },
  })

  const complementarioMutation = useMutation({
    mutationFn: (params: { orden_id?: string; diagnostico_inicial: string; resultado_prueba_ruta: string; sintomas_adicionales?: string; vehiculo_id: string }) =>
      api.post('/ai/diagnostico/complementario', params),
    onSuccess: (res: any) => {
      const data = res.data.data
      const agent = data.analisis?.agent_used
      const content = [
        '**Diagnósticos adicionales sugeridos:**',
        ...(data.diagnosticos_adicionales || []).map((d: string) => `• ${d}`),
        '\n**Pasos de verificación:**',
        ...(data.pasos_verificacion || []).map((p: string) => `• ${p}`),
        data.requiere_presupuesto_adicional ? '\n**Requiere presupuesto adicional**' : '',
        '',
        data.analisis?.content || '',
      ].filter(Boolean).join('\n')
      setMensajes(m => [...m, { role: 'assistant', content, agent, timestamp: new Date() }])
    },
  })

  const inspeccionMutation = useMutation({
    mutationFn: (params: { vehiculo_id: string; orden_id?: string }) =>
      api.post('/ai/diagnostico/inspeccion', params),
    onSuccess: (res: any) => {
      const data = res.data.data
      const agent = data.analisis?.agent_used
      const checklist = (data.checklist || []).map((item: any) => {
        const estado = item.estado === 'ok' ? '✅' : item.estado === 'observacion' ? '⚠️' : '❌'
        return `• ${estado} ${item.item || item.nombre || 'Sin descripción'}`
      }).join('\n')
      const content = [
        '**Checklist de inspección:**',
        checklist,
        data.hallazgos?.length ? `\n**Hallazgos:**\n${data.hallazgos.map((h: string) => `• ${h}`).join('\n')}` : '',
        `\n**Nivel de riesgo:** ${data.nivel_riesgo || 'bajo'}`,
        data.requiere_autorizacion_cliente ? '\n**Requiere autorización del cliente**' : '',
        '',
        data.analisis?.content || '',
      ].filter(Boolean).join('\n')
      setMensajes(m => [...m, { role: 'assistant', content, agent, timestamp: new Date() }])
    },
  })

  const isLoading = clienteMutation.isPending || comercialMutation.isPending || diagnosticoMutation.isPending
    || recepcionMutation.isPending || cotizarMutation.isPending || complementarioMutation.isPending || inspeccionMutation.isPending

  const handleSend = () => {
    if (!input.trim() || isLoading) return
    const texto = input.trim()
    setInput('')
    setMensajes(m => [...m, { role: 'user', content: texto, timestamp: new Date() }])

    const onError = () => setMensajes(m => [...m, {
      role: 'assistant',
      content: 'El servicio de IA no está disponible. Configurá ANTHROPIC_API_KEY o MINIMAX_API_KEY en el servidor.',
      timestamp: new Date(),
    }])

    const matchDescuento = texto.match(/descuento\s*(?:del?\s*)?(\d+)\s*%.*?(\d[\d,.]*)/i)
      || texto.match(/cotiza.*?(\d[\d,.]*)/i)

    if (matchDescuento || /\b(precio|costo|cu[aá]nto)\b/i.test(texto)) {
      const subtotal = 450000
      const descuento = matchDescuento ? parseFloat(matchDescuento[1]) : 10
      comercialMutation.mutate(
        { subtotal, descuento_solicitado: descuento, motivo: texto },
        { onError }
      )
    } else if (/\bcotiza[rm]?\b|presupuesto/i.test(texto)) {
      cotizarMutation.mutate(
        { diagnosticos: [texto], repuestos_ids: [], servicios_ids: [] },
        { onError }
      )
    } else if (/\binspeccion|checklist|inspeccionar\b/i.test(texto)) {
      inspeccionMutation.mutate(
        { vehiculo_id: '00000000-0000-0000-0000-000000000000' },
        { onError }
      )
    } else if (/\bprueba de ruta|complementario|persiste|ya cambi[eé]|sigue fallando\b/i.test(texto)) {
      complementarioMutation.mutate(
        { diagnostico_inicial: texto, resultado_prueba_ruta: 'fallida', vehiculo_id: '00000000-0000-0000-0000-000000000000' },
        { onError }
      )
    } else if (/\brecepci[oó]n|recibir|ingreso del veh[ií]culo|entra al taller\b/i.test(texto)) {
      recepcionMutation.mutate(
        { descripcion_cliente: texto, tipo_visita: 'reparacion' },
        { onError }
      )
    } else if (/\b(sintoma|falla|ruido|vibra|frena|motor|problema|diagnos|repara)\b/i.test(texto)) {
      diagnosticoMutation.mutate(texto, { onError })
    } else {
      clienteMutation.mutate(texto, { onError })
    }
  }

  const handleSugerencia = (s: string) => setInput(s)

  function renderContent(content: string) {
    return content.split('\n').map((line, i) => {
      if (line.startsWith('**') && line.includes('**')) {
        const match = line.match(/\*\*(.+?)\*\*/)
        const text = match ? match[1] : line
        return <p key={i} className="font-semibold text-white">{text}{line.replace(/\*\*.+?\*\*/, '')}</p>
      }
      if (line.startsWith('• ')) {
        return <p key={i} className="pl-3" style={{ color: '#5B6167' }}>· {line.slice(2)}</p>
      }
      if (line === '') return <div key={i} className="h-2" />
      return <p key={i} style={{ color: '#5B6167' }}>{line}</p>
    })
  }

  return (
    <div className="flex flex-col h-[calc(100vh-8rem)] lg:h-[calc(100vh-6rem)]">
      {/* Header */}
      <div className="mb-4">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 bg-gradient-to-br from-corp-accent to-indigo-600 rounded-xl flex items-center justify-center shadow-lg shadow-corp-accent/20">
            <Bot size={22} className="text-white" />
          </div>
          <div>
            <h1 className="page-title text-xl">Asistente IA del Taller</h1>
            <p className="page-subtitle text-sm">
              Agentes: <span style={{ color: '#3B82F6' }} className="font-medium">Cliente</span>
              {' · '}<span style={{ color: '#F59E0B' }} className="font-medium">Comercial</span>
              {' · '}<span style={{ color: '#10B981' }} className="font-medium">Diagnóstico</span>
            </p>
          </div>
        </div>
      </div>

      {/* Chat */}
      <div className="flex-1 card flex flex-col overflow-hidden">
        <div className="flex-1 overflow-y-auto p-4 lg:p-6 space-y-4">
          {mensajes.length === 0 && (
            <div className="h-full flex flex-col items-center justify-center text-center py-10">
              <div className="w-16 h-16 rounded-2xl flex items-center justify-center mb-4" style={{ background: 'rgba(59,130,246,0.1)' }}>
                <Sparkles size={32} className="text-corp-accent" />
              </div>
              <h2 className="text-lg font-semibold text-white">¿En qué te ayudo hoy?</h2>
              <p className="text-sm mt-1 mb-6 max-w-md" style={{ color: '#5B6167' }}>
                Tres agentes de IA trabajando juntos: atención al cliente, cotizaciones y diagnóstico técnico
              </p>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 max-w-lg w-full">
                {SUGERENCIAS.map((s) => {
                  const Icon = s.icono
                  return (
                    <button
                      key={s.texto}
                      onClick={() => handleSugerencia(s.texto)}
                      className="text-left px-4 py-3 text-sm rounded-xl transition-colors flex items-start gap-2 group"
                      style={{
                        background: '#F1F3F5',
                        color: '#5B6167',
                        border: '1px solid rgba(120,125,130,0.15)',
                      }}
                      onMouseEnter={e => (e.currentTarget.style.background = 'rgba(255,255,255,0.05)')}
                      onMouseLeave={e => (e.currentTarget.style.background = '#F1F3F5')}
                    >
                      <Icon size={16} className="text-corp-accent shrink-0 mt-0.5" />
                      <span>{s.texto}</span>
                      <ArrowRight size={14} className="text-corp-accent transition-colors ml-auto shrink-0 mt-0.5" style={{ opacity: 0.4 }} />
                    </button>
                  )
                })}
              </div>
            </div>
          )}

          {mensajes.map((m, i) => (
            <div key={i} className={`flex ${m.role === 'user' ? 'justify-end' : 'justify-start'}`}>
              {m.role === 'assistant' && (
                <div className="w-8 h-8 bg-corp-accent rounded-lg flex items-center justify-center mr-2 shrink-0 mt-0.5 shadow-sm">
                  <Bot size={16} className="text-white" />
                </div>
              )}
              <div
                className={`max-w-[80%] rounded-2xl px-4 py-3 space-y-1 ${
                  m.role === 'user'
                    ? 'bg-corp-accent text-white rounded-br-sm shadow-sm'
                    : 'rounded-bl-sm'
                }`}
                style={m.role === 'assistant' ? { background: '#F1F3F5', border: '1px solid rgba(120,125,130,0.12)' } : {}}
              >
                {m.role === 'user' ? (
                  <p className="text-sm">{m.content}</p>
                ) : (
                  <div className="text-sm space-y-1">{renderContent(m.content)}</div>
                )}
                <div className="flex items-center justify-between mt-2">
                  <p className={`text-xs ${m.role === 'user' ? 'text-blue-200' : ''}`} style={m.role === 'assistant' ? { color: '#6B7280' } : {}}>
                    {m.timestamp.toLocaleTimeString('es-CO', { hour: '2-digit', minute: '2-digit' })}
                  </p>
                  {m.agent && (
                    <span className={`badge ${AGENTE_COLORS[m.agent] || 'badge-neutral'}`}>
                      {m.agent}
                    </span>
                  )}
                </div>
              </div>
            </div>
          ))}

          {isLoading && (
            <div className="flex justify-start">
              <div className="w-8 h-8 bg-corp-accent rounded-lg flex items-center justify-center mr-2 shrink-0 shadow-sm">
                <Bot size={16} className="text-white" />
              </div>
              <div
                className="rounded-2xl rounded-bl-sm px-4 py-3 flex items-center gap-2 text-sm"
                style={{ background: '#F1F3F5', color: '#5B6167', border: '1px solid rgba(120,125,130,0.12)' }}
              >
                <Loader2 size={16} className="animate-spin" /> Analizando...
              </div>
            </div>
          )}
        </div>

        {/* Input */}
        <div className="p-4" style={{ borderTop: '1px solid rgba(120,125,130,0.12)' }}>
          <div className="flex gap-3">
            <input
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={(e) => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); handleSend() } }}
              placeholder="Escribí tu consulta — el agente adecuado responderá automáticamente..."
              disabled={isLoading}
              className="input flex-1 text-sm"
            />
            <button
              onClick={handleSend}
              disabled={!input.trim() || isLoading}
              className="btn-primary p-2.5 rounded-xl disabled:opacity-50"
            >
              <Send size={18} />
            </button>
          </div>
          <p className="text-xs mt-2 text-center" style={{ color: '#6B7280' }}>
            Requiere ANTHROPIC_API_KEY o MINIMAX_API_KEY configurada en el servidor
          </p>
        </div>
      </div>
    </div>
  )
}
