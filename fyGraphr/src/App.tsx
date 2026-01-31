import { TradingChart } from './components';
import { Dashboard } from './components/Dashboard';
import { ErrorBoundary } from './ErrorBoundary';
import './styles/globals.css';

type AppMode = 'dashboard' | 'chart';

function App() {
  // Detectar parametro de URL para modo (ej: ?mode=chart)
  // Por defecto usa dashboard
  const urlParams = new URLSearchParams(window.location.search);
  const mode: AppMode = (urlParams.get('mode') as AppMode) || 'dashboard';

  return (
    <ErrorBoundary>
      {mode === 'dashboard' ? (
        <Dashboard />
      ) : (
        <div className="app">
          <TradingChart />
        </div>
      )}
    </ErrorBoundary>
  );
}

export default App;
