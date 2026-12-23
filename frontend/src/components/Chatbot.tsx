import React, { useEffect, useRef, useState } from 'react';
import { History, MessageCircle, Plus, Sparkles, Trash2, X } from 'lucide-react';
import type { ChatSession } from '../types/chat';
import { ChatInput } from './ChatInput';
import { ChatMessage } from './ChatMessage';

interface ChatbotProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  sessions: ChatSession[];
  activeSession: ChatSession | null;
  isStreaming: boolean;
  onSelectSession: (id: string) => void;
  onNewSession: () => void;
  onDeleteSession: (id: string) => void;
  onSendMessage: (text: string) => void;
  onStopStreaming: () => void;
}

/** Chat window floating over the map. It stays mounted while closed, so a draft or a running reply isn't lost. */
export const Chatbot: React.FC<ChatbotProps> = ({
  open, onOpenChange, sessions, activeSession, isStreaming,
  onSelectSession, onNewSession, onDeleteSession, onSendMessage, onStopStreaming,
}) => {
  const [showHistory, setShowHistory] = useState(false);
  const panelRef = useRef<HTMLElement>(null);
  const launcherRef = useRef<HTMLButtonElement>(null);
  const scrollRef = useRef<HTMLDivElement>(null);
  const messages = activeSession?.messages ?? [];

  useEffect(() => {
    if (open) panelRef.current?.querySelector('textarea')?.focus();
  }, [open]);

  /* Keep the latest message in view */
  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight });
  }, [activeSession?.messages, open, showHistory]);

  const close = () => {
    onOpenChange(false);
    // The launcher is hidden until the panel closes, so focus it on the next frame
    requestAnimationFrame(() => launcherRef.current?.focus());
  };

  return (
    <>
      <button ref={launcherRef} type="button" className="chatbot-launcher" hidden={open} onClick={() => onOpenChange(true)}>
        <MessageCircle size={20} /> Ask Greenway
      </button>

      <section
        ref={panelRef}
        className="chatbot"
        role="dialog"
        aria-label="Greenway chatbot"
        hidden={!open}
        onKeyDown={e => { if (e.key === 'Escape') close(); }}
      >
        <header className="chatbot-header">
          <Sparkles size={16} style={{ color: 'var(--accent)' }} aria-hidden="true" />
          <h2>{showHistory ? 'Conversations' : 'Greenway'}</h2>
          <button type="button" className="icon-btn" aria-label="Conversations" title="Conversations" aria-pressed={showHistory} onClick={() => setShowHistory(v => !v)}>
            <History size={17} />
          </button>
          <button type="button" className="icon-btn" aria-label="New chat" title="New chat" onClick={() => { onNewSession(); setShowHistory(false); }}>
            <Plus size={17} />
          </button>
          <button type="button" className="icon-btn" aria-label="Close chat" title="Close chat" onClick={close}>
            <X size={17} />
          </button>
        </header>

        {showHistory ? (
          <ul className="chatbot-history">
            {sessions.map(s => (
              <li key={s.id} className={`session-item ${s.id === activeSession?.id ? 'active' : ''}`}>
                <button type="button" className="session-label" onClick={() => { onSelectSession(s.id); setShowHistory(false); }}>
                  {s.title}
                </button>
                <button type="button" className="icon-btn" aria-label={`Delete ${s.title}`} title="Delete" onClick={() => onDeleteSession(s.id)}>
                  <Trash2 size={14} />
                </button>
              </li>
            ))}
          </ul>
        ) : (
          <div className="messages-scroll" ref={scrollRef}>
            {messages.length === 0 ? (
              <div className="empty-state">
                <h3>Where are you heading?</h3>
                <p>Ask about the trip on the map, the weather, flights or greener ways to get there.</p>
              </div>
            ) : (
              messages.map(msg => <ChatMessage key={msg.id} message={msg} />)
            )}
          </div>
        )}

        {/* Hidden, not removed, behind the conversation list so the draft survives */}
        <div hidden={showHistory}>
          <ChatInput
            onSendMessage={onSendMessage}
            onStopStreaming={onStopStreaming}
            isStreaming={isStreaming}
            showSuggestions={messages.length === 0}
          />
        </div>
      </section>
    </>
  );
};
