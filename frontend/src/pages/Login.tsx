import { useState, type FormEvent } from 'react'
import { useNavigate } from 'react-router-dom'
import { useAuth } from '../contexts/AuthContext'
import { Loader2, Eye, EyeOff, Lock, User, Wrench } from 'lucide-react'
import BrandLogo from '../components/BrandLogo'
import { branding } from '../config/branding'

export default function Login() {
  const { login } = useAuth()
  const navigate = useNavigate()
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)
  const [showPassword, setShowPassword] = useState(false)

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault()
    setError('')
    setLoading(true)
    try {
      await login(username, password)
      navigate('/')
    } catch {
      setError('Usuario o contraseña incorrectos')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div
      className="min-h-screen flex"
      style={{ background: '#ECEEF1' }}
    >
      {/* Panel izquierdo — branding */}
      <div
        className="hidden lg:flex lg:w-[45%] flex-col items-center justify-center p-12 relative overflow-hidden"
        style={{ background: '#FFFFFF', borderRight: '1px solid rgba(120,125,130,0.1)' }}
      >
        {/* Decoración de fondo */}
        <div
          className="absolute inset-0 pointer-events-none"
          style={{
            background: 'radial-gradient(ellipse at 60% 20%, rgba(59,130,246,0.08) 0%, transparent 60%)',
          }}
        />
        {/* Grid decorativo */}
        <div
          className="absolute inset-0 pointer-events-none opacity-[0.03]"
          style={{
            backgroundImage: 'linear-gradient(rgba(120,125,130,1) 1px, transparent 1px), linear-gradient(90deg, rgba(120,125,130,1) 1px, transparent 1px)',
            backgroundSize: '48px 48px',
          }}
        />

        <div className="relative z-10 text-center max-w-xs">
          <div
            className="accent-icon-box w-20 h-20 rounded-2xl flex items-center justify-center mx-auto mb-8"
            style={{ background: '#3B82F6', boxShadow: '0 0 40px rgba(59,130,246,0.3)' }}
          >
            <BrandLogo size={48} fallbackClassName="text-white" />
          </div>
          <h1 className="text-3xl font-bold text-white mb-3">{branding.appName}</h1>
          <p className="text-base mb-1" style={{ color: '#5B6167' }}>{branding.tagline}</p>
          <p className="text-sm" style={{ color: '#6B7280' }}>{branding.companyName}</p>

          {/* Features */}
          <div className="mt-8 space-y-2 text-left">
            {[
              'Gestión de clientes y vehículos',
              'Diagnóstico asistido por IA',
              'Control de inventario y citas',
            ].map(f => (
              <div key={f} className="flex items-center gap-2.5 text-sm" style={{ color: '#5B6167' }}>
                <div
                  className="w-1.5 h-1.5 rounded-full shrink-0"
                  style={{ background: '#3B82F6' }}
                />
                {f}
              </div>
            ))}
          </div>
        </div>

        <p className="absolute bottom-6 text-xs" style={{ color: '#6B7280' }}>
          {branding.appName} &copy; {new Date().getFullYear()}
        </p>
      </div>

      {/* Panel derecho — login form */}
      <div className="flex-1 flex items-center justify-center p-6" style={{ background: '#ECEEF1' }}>
        <div className="w-full max-w-sm">

          {/* Logo móvil */}
          <div className="lg:hidden text-center mb-8">
            <div
              className="accent-icon-box w-14 h-14 rounded-2xl flex items-center justify-center mx-auto mb-4"
              style={{ background: '#3B82F6' }}
            >
              <BrandLogo size={32} fallbackClassName="text-white" />
            </div>
            <h1 className="text-2xl font-bold text-white">{branding.appName}</h1>
            <p className="text-sm mt-1" style={{ color: '#5B6167' }}>{branding.tagline}</p>
          </div>

          {/* Card del formulario */}
          <div
            className="rounded-2xl p-8"
            style={{ background: '#FFFFFF', border: '1px solid rgba(120,125,130,0.15)' }}
          >
            <div className="flex items-center gap-2 mb-6">
              <Wrench size={18} style={{ color: '#3B82F6' }} />
              <div>
                <h2 className="text-lg font-bold text-white leading-tight">Acceso al sistema</h2>
                <p className="text-xs" style={{ color: '#6B7280' }}>Ingresa tus credenciales</p>
              </div>
            </div>

            <form onSubmit={handleSubmit} className="space-y-4">
              <div>
                <label className="form-label">Usuario</label>
                <div className="relative">
                  <User size={15} className="absolute left-3.5 top-1/2 -translate-y-1/2" style={{ color: '#6B7280' }} />
                  <input
                    type="text"
                    value={username}
                    onChange={(e) => setUsername(e.target.value)}
                    className="input pl-10"
                    placeholder="Nombre de usuario"
                    autoComplete="username"
                    required
                  />
                </div>
              </div>

              <div>
                <label className="form-label">Contraseña</label>
                <div className="relative">
                  <Lock size={15} className="absolute left-3.5 top-1/2 -translate-y-1/2" style={{ color: '#6B7280' }} />
                  <input
                    type={showPassword ? 'text' : 'password'}
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    className="input pl-10 pr-10"
                    placeholder="••••••••"
                    autoComplete="current-password"
                    required
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword(!showPassword)}
                    className="absolute right-3 top-1/2 -translate-y-1/2 transition-colors"
                    style={{ color: '#6B7280' }}
                  >
                    {showPassword ? <EyeOff size={15} /> : <Eye size={15} />}
                  </button>
                </div>
              </div>

              {error && (
                <div
                  className="text-sm px-4 py-3 rounded-lg flex items-center gap-2"
                  style={{ background: 'rgba(239,68,68,0.1)', border: '1px solid rgba(239,68,68,0.2)', color: '#DC2626' }}
                >
                  <div className="w-1.5 h-1.5 rounded-full shrink-0" style={{ background: '#EF4444' }} />
                  {error}
                </div>
              )}

              <button
                type="submit"
                disabled={loading}
                className="w-full btn-primary flex items-center justify-center gap-2 py-3 mt-2"
              >
                {loading ? <><Loader2 size={16} className="animate-spin" /> Ingresando...</> : 'Iniciar sesión'}
              </button>
            </form>
          </div>

          <p className="text-center text-xs mt-5" style={{ color: '#6B7280' }}>
            {branding.companyName} &copy; {new Date().getFullYear()}
          </p>
        </div>
      </div>
    </div>
  )
}
