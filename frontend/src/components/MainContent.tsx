import type { ReactNode } from 'react'

type MainContentProps = {
  children: ReactNode
}

export default function MainContent({ children }: MainContentProps) {
  return <main className="flex-1 p-6 md:p-10">{children}</main>
}
