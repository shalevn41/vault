import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { AuthProvider, useAuth } from './context/AuthContext'
import { ProtectedRoute } from './components/ProtectedRoute'
import { defaultPathForRole } from './lib/nav'
import { Login } from './pages/Login'
import { Chat } from './pages/Chat'
import { Documents } from './pages/Documents'
import { Analytics } from './pages/Analytics'
import { Users } from './pages/Users'
import { Orgs } from './pages/Orgs'

/** Sends each role to its own home screen. super_admin must never land on
 *  /chat — it has no org_id, so the chat endpoint would reject it. */
function DefaultRedirect() {
  const { user, loading } = useAuth()
  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-bg">
        <span className="text-muted">טוען...</span>
      </div>
    )
  }
  if (!user) return <Navigate to="/login" replace />
  return <Navigate to={defaultPathForRole(user.role)} replace />
}

function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <Routes>
          <Route path="/login" element={<Login />} />
          <Route
            path="/chat"
            element={
              <ProtectedRoute allowedRoles={['viewer', 'editor', 'org_admin']}>
                <Chat />
              </ProtectedRoute>
            }
          />
          <Route
            path="/documents"
            element={
              <ProtectedRoute allowedRoles={['editor']}>
                <Documents />
              </ProtectedRoute>
            }
          />
          <Route
            path="/analytics"
            element={
              <ProtectedRoute allowedRoles={['editor', 'org_admin']}>
                <Analytics />
              </ProtectedRoute>
            }
          />
          <Route
            path="/users"
            element={
              <ProtectedRoute allowedRoles={['org_admin']}>
                <Users />
              </ProtectedRoute>
            }
          />
          <Route
            path="/orgs"
            element={
              <ProtectedRoute allowedRoles={['super_admin']}>
                <Orgs />
              </ProtectedRoute>
            }
          />
          <Route path="*" element={<DefaultRedirect />} />
        </Routes>
      </AuthProvider>
    </BrowserRouter>
  )
}

export default App
