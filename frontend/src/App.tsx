import { useState } from 'react'
import MainLayout from './components/MainLayout.tsx'
import DashboardPage from './pages/DashboardPage.tsx'
import ChatPage from './pages/ChatPage.tsx'
import SettingsPage from './pages/SettingsPage.tsx'

export type AppPage = 'dashboard' | 'chat' | 'settings'

function App() {
  const [activePage, setActivePage] = useState<AppPage>('dashboard')

  return (
    <MainLayout activePage={activePage} onNavigate={setActivePage}>
      {activePage === 'dashboard' && <DashboardPage />}
      {activePage === 'chat' && <ChatPage />}
      {activePage === 'settings' && <SettingsPage />}
    </MainLayout>
  )
}

export default App
