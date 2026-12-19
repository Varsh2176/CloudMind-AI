import React, { useEffect, useState } from 'react'
import { api } from './api'
import { Layout } from './components/Layout'
import { OverviewPage } from './pages/OverviewPage'
import { SimulationPage } from './pages/SimulationPage'
import { ResourcesPage } from './pages/ResourcesPage'
import { RecommendationsPage } from './pages/RecommendationsPage'
import { MemoryPage } from './pages/MemoryPage'
import { DecisionsPage } from './pages/DecisionsPage'
import { ConstraintsPage } from './pages/ConstraintsPage'
import { AnalyticsPage } from './pages/AnalyticsPage'

export default function App() {
  const [activePage, setActivePage] = useState('overview')
  const [darkMode, setDarkMode] = useState(() => {
    try {
      const saved = localStorage.getItem('cloudmind-theme')
      return saved ? saved === 'dark' : true
    } catch {
      return true
    }
  })
  const [systemStatus, setSystemStatus] = useState(null)
  const [refreshKey, setRefreshKey] = useState(0)
  const [resetting, setResetting] = useState(false)

  useEffect(() => {
    const root = document.documentElement
    if (darkMode) {
      root.classList.add('dark')
    } else {
      root.classList.remove('dark')
    }
    try {
      localStorage.setItem('cloudmind-theme', darkMode ? 'dark' : 'light')
    } catch {
      // ignore storage errors
    }
  }, [darkMode])

  useEffect(() => {
    api
      .getHealth()
      .then((res) => setSystemStatus(res))
      .catch(() => setSystemStatus(null))
  }, [refreshKey])

  const triggerRefresh = () => setRefreshKey((k) => k + 1)

  const handleResetDemo = async () => {
    setResetting(true)
    try {
      await api.resetDemo()
      triggerRefresh()
    } finally {
      setResetting(false)
    }
  }

  const renderPage = () => {
    switch (activePage) {
      case 'overview':
        return <OverviewPage onNavigate={setActivePage} refreshKey={refreshKey} />
      case 'simulation':
        return <SimulationPage />
      case 'resources':
        return <ResourcesPage refreshKey={refreshKey} />
      case 'recommendations':
        return <RecommendationsPage onDataChanged={triggerRefresh} refreshKey={refreshKey} />
      case 'memory':
        return <MemoryPage refreshKey={refreshKey} />
      case 'decisions':
        return <DecisionsPage refreshKey={refreshKey} />
      case 'constraints':
        return <ConstraintsPage onDataChanged={triggerRefresh} refreshKey={refreshKey} />
      case 'analytics':
        return <AnalyticsPage refreshKey={refreshKey} />
      default:
        return <OverviewPage onNavigate={setActivePage} refreshKey={refreshKey} />
    }
  }

  return (
    <Layout
      activePage={activePage}
      onNavigate={setActivePage}
      darkMode={darkMode}
      onToggleTheme={() => setDarkMode((d) => !d)}
      systemStatus={systemStatus}
      onResetDemo={handleResetDemo}
      resetting={resetting}
    >
      {renderPage()}
    </Layout>
  )
}
