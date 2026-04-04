import type { ReactNode } from 'react'
import type { AppPage } from '../App'
import Sidebar from './Sidebar'
import MainContent from './MainContent'

type MainLayoutProps = {
  children: ReactNode
  activePage: AppPage
  onNavigate: (page: AppPage) => void
}

export default function MainLayout({ children, activePage, onNavigate }: MainLayoutProps) {
  return (
    <div className="min-h-screen p-0 md:p-6">
      <div className="mx-auto flex min-h-screen w-full max-w-7xl flex-col overflow-hidden rounded-none border border-slate-200 bg-white/60 shadow-sm md:flex-row md:rounded-2xl">
        <Sidebar activePage={activePage} onNavigate={onNavigate} />
        <MainContent>{children}</MainContent>
      </div>
    </div>
  )
}
