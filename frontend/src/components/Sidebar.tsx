import type { AppPage } from '../App'

type MenuItem = {
  label: string
  page?: AppPage
}

const menuItems: MenuItem[] = [
  { label: 'Dashboard', page: 'dashboard' },
  { label: 'Chat', page: 'chat' },
  { label: 'Deployments' },
  { label: 'Settings', page: 'settings' },
]

type SidebarProps = {
  activePage: AppPage
  onNavigate: (page: AppPage) => void
}

export default function Sidebar({ activePage, onNavigate }: SidebarProps) {
  return (
    <aside className="w-full border-b border-slate-200 bg-white/70 p-6 backdrop-blur md:w-72 md:border-b-0 md:border-r">
      <div className="mb-8">
        <p className="text-xs font-semibold uppercase tracking-[0.2em] text-slate-500">DevOps AI</p>
        <h1 className="mt-2 text-2xl font-semibold text-slate-900">Assistant</h1>
      </div>

      <nav aria-label="Primary" className="space-y-2">
        {menuItems.map((item) => (
          <button
            key={item.label}
            type="button"
            onClick={() => {
              if (item.page) {
                onNavigate(item.page)
              }
            }}
            disabled={!item.page}
            className={`w-full rounded-xl px-3 py-2 text-left text-sm font-medium transition ${
              item.page === activePage
                ? 'bg-sky-100 text-sky-900'
                : item.page
                  ? 'text-slate-700 hover:bg-slate-100 hover:text-slate-900'
                  : 'text-slate-400 cursor-not-allowed'
            }`}
          >
            {item.label}
          </button>
        ))}
      </nav>
    </aside>
  )
}
