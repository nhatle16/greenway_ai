import { useRef, useState } from 'react';
import { Leaf, Moon, Sun } from 'lucide-react';
import { Chatbot } from './components/Chatbot';
import { MapView } from './components/MapView';
import { useChatStream, getUserId } from './hooks/useChatStream';
import { useThreadState } from './hooks/useThreadState';

/** Root application shell: the map fills the page and the chatbot floats over it. */
export function App() {
  const {
    sessions,
    activeThreadId,
    activeSession,
    isStreaming,
    setActiveThreadId,
    createNewSession,
    deleteSession,
    sendMessage,
    stopStreaming
  } = useChatStream();

  const [chatOpen, setChatOpen] = useState(false);
  const [theme, setTheme] = useState(document.documentElement.dataset.theme);
  const threadState = useThreadState(activeThreadId, getUserId(), isStreaming);
  // The route on the map, so the chatbot knows what "this trip" means; only read when sending
  const mapRoute = useRef<string | null>(null);

  const nextTheme = theme === 'light' ? 'dark' : 'light';
  const toggleTheme = () => {
    document.documentElement.dataset.theme = nextTheme;
    localStorage.setItem('greenway_theme', nextTheme);
    setTheme(nextTheme);
  };

  return (
    <div className="app-shell">
      <header className="top-bar">
        <h1 className="brand"><Leaf size={18} aria-hidden="true" /> Greenway AI</h1>
        <button
          type="button"
          className="theme-toggle"
          aria-label={`Switch to ${nextTheme} theme`}
          title={`Switch to ${nextTheme} theme`}
          onClick={toggleTheme}
        >
          {theme === 'light' ? <Moon size={15} /> : <Sun size={15} />}
        </button>
      </header>

      <MapView
        key={activeThreadId ?? ''}
        state={threadState}
        chatOpen={chatOpen}
        onRouteChange={route => { mapRoute.current = route; }}
      />

      <Chatbot
        open={chatOpen}
        onOpenChange={setChatOpen}
        sessions={sessions}
        activeSession={activeSession}
        isStreaming={isStreaming}
        onSelectSession={setActiveThreadId}
        onNewSession={createNewSession}
        onDeleteSession={deleteSession}
        onSendMessage={text => sendMessage(text, mapRoute.current)}
        onStopStreaming={stopStreaming}
      />
    </div>
  );
}

export default App;
