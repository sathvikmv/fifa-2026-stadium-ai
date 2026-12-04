/**
 * StadiumIQ Fan App — ARIA Chat Page
 * Full conversational AI interface powered by Gemini 2.5 Pro.
 * Supports text input, voice trigger, image attachment, and emergency escalation.
 */
import { useCallback, useEffect, useRef, useState } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { useMutation } from '@tanstack/react-query';
import { v4 as uuidv4 } from 'uuid';
import {
  Send, Mic, ImagePlus, Bot, User, Sparkles,
  AlertTriangle, ChevronRight, Loader2, X, Volume2,
} from 'lucide-react';
import { fanApi } from '../../api/client';
import { VENUE_ID } from '../../hooks/useVenue';
import toast from 'react-hot-toast';

interface Message {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  timestamp: Date;
  sources?: string[];
  suggested_actions?: string[];
  emergency?: boolean;
}

const STARTER_PROMPTS = [
  'How do I get to my seat in Section 214?',
  'What\'s the nearest halal food stand?',
  'Where can I find an accessible restroom?',
  'Is parking Lot B still available?',
  'What are the rules for extra time?',
];

function TypingDots() {
  return (
    <div className="flex gap-1 items-center py-1" aria-label="ARIA is typing">
      {[0, 1, 2].map(i => (
        <motion.div
          key={i}
          className="w-2 h-2 rounded-full bg-violet-400"
          animate={{ y: [0, -5, 0] }}
          transition={{ duration: 0.7, delay: i * 0.15, repeat: Infinity }}
        />
      ))}
    </div>
  );
}

function MessageBubble({ msg }: { msg: Message }) {
  const isUser = msg.role === 'user';

  return (
    <motion.div
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      className={`flex gap-3 ${isUser ? 'flex-row-reverse' : 'flex-row'}`}
    >
      {/* Avatar */}
      <div
        className={`w-8 h-8 rounded-full flex items-center justify-center shrink-0 mt-0.5
          ${isUser ? 'bg-blue-600' : 'bg-gradient-to-br from-violet-600 to-blue-600'}`}
      >
        {isUser
          ? <User size={14} className="text-white" aria-hidden="true" />
          : <Bot size={14} className="text-white" aria-hidden="true" />
        }
      </div>

      <div className={`flex flex-col gap-2 max-w-[78%] ${isUser ? 'items-end' : 'items-start'}`}>
        {/* Emergency badge */}
        {msg.emergency && (
          <div className="flex items-center gap-1.5 bg-red-900/60 border border-red-500/50 rounded-lg px-3 py-1.5">
            <AlertTriangle size={13} className="text-red-400 shrink-0" aria-hidden="true" />
            <span className="text-xs text-red-200 font-semibold">Emergency response activated</span>
          </div>
        )}

        {/* Message bubble */}
        <div
          className={`rounded-2xl px-4 py-3 text-sm leading-relaxed
            ${isUser
              ? 'bg-violet-600 text-white rounded-tr-sm'
              : 'glass text-slate-200 rounded-tl-sm'
            }
            ${msg.emergency ? 'border border-red-500/40' : ''}
          `}
        >
          {/* Render newlines as paragraphs */}
          {msg.content.split('\n').map((line, i) => {
            if (!line.trim()) return <div key={i} className="h-1" />;
            if (line.match(/^\d+\.\s/)) {
              return (
                <div key={i} className="flex gap-2 mt-1">
                  <span className="shrink-0 opacity-60">{line.match(/^\d+/)![0]}.</span>
                  <span>{line.replace(/^\d+\.\s/, '')}</span>
                </div>
              );
            }
            if (line.startsWith('- ') || line.startsWith('• ')) {
              return <div key={i} className="flex gap-2 mt-0.5"><span className="opacity-60">•</span><span>{line.slice(2)}</span></div>;
            }
            if (line.startsWith('**') && line.endsWith('**')) {
              return <p key={i} className="font-semibold text-white mt-1">{line.slice(2, -2)}</p>;
            }
            return <p key={i}>{line}</p>;
          })}
        </div>

        {/* Sources */}
        {!isUser && msg.sources && msg.sources.length > 0 && (
          <div className="px-1">
            <span className="text-[10px] text-slate-600">
              via {msg.sources.slice(0, 2).join(', ')}
            </span>
          </div>
        )}

        {/* Suggested actions */}
        {!isUser && msg.suggested_actions && msg.suggested_actions.length > 0 && (
          <div className="flex flex-col gap-1.5 w-full">
            {msg.suggested_actions.map((action, i) => (
              <button
                key={i}
                className="flex items-center justify-between glass rounded-xl px-3 py-2 text-xs text-slate-300 hover:text-white text-left transition-colors"
                aria-label={`Follow-up: ${action}`}
              >
                <span>{action}</span>
                <ChevronRight size={12} className="text-slate-500 shrink-0" aria-hidden="true" />
              </button>
            ))}
          </div>
        )}

        <span className="text-[10px] text-slate-600 px-1">
          {msg.timestamp.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
        </span>
      </div>
    </motion.div>
  );
}

export function ChatPage() {
  const [messages, setMessages] = useState<Message[]>([
    {
      id: '0',
      role: 'assistant',
      content: "Hi! I'm ARIA, your AI guide for FIFA World Cup 2026. 🏆\n\nI can help you navigate the stadium, find food, check the score, answer rules questions, and a lot more. Just ask me anything — in any language!",
      timestamp: new Date(),
    },
  ]);
  const [input, setInput] = useState('');
  const [sessionId, setSessionId] = useState<string | undefined>();
  const [isTyping, setIsTyping] = useState(false);
  const bottomRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);

  // Scroll to bottom on new messages
  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, isTyping]);

  const sendMutation = useMutation({
    mutationFn: (message: string) =>
      fanApi.chat({ message, session_id: sessionId, venue_id: VENUE_ID }),
    onSuccess: data => {
      if (!sessionId) setSessionId(data.session_id);
      setIsTyping(false);
      setMessages(prev => [
        ...prev,
        {
          id: uuidv4(),
          role: 'assistant',
          content: data.reply,
          timestamp: new Date(),
          sources: data.sources,
          suggested_actions: data.suggested_actions,
          emergency: data.emergency,
        },
      ]);
    },
    onError: (err: Error) => {
      setIsTyping(false);
      toast.error(err.message);
      setMessages(prev => [
        ...prev,
        {
          id: uuidv4(),
          role: 'assistant',
          content: "I'm having a moment. Please try again in a few seconds.",
          timestamp: new Date(),
        },
      ]);
    },
  });

  const handleSend = useCallback((text: string) => {
    const trimmed = text.trim();
    if (!trimmed || isTyping) return;

    setMessages(prev => [
      ...prev,
      { id: uuidv4(), role: 'user', content: trimmed, timestamp: new Date() },
    ]);
    setInput('');
    setIsTyping(true);
    sendMutation.mutate(trimmed);
    inputRef.current?.focus();
  }, [isTyping, sendMutation]);

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSend(input);
    }
  };

  return (
    <div className="flex flex-col h-full">
      {/* Header */}
      <div className="glass-dark safe-top border-b border-white/10 px-4 pt-4 pb-3 shrink-0">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-full bg-gradient-to-br from-violet-600 to-blue-600 flex items-center justify-center">
            <Sparkles size={18} className="text-white" aria-hidden="true" />
          </div>
          <div>
            <div className="text-base font-bold text-white">ARIA</div>
            <div className="flex items-center gap-1.5">
              <div className="w-1.5 h-1.5 rounded-full bg-green-400 animate-pulse" aria-hidden="true" />
              <span className="text-[11px] text-green-400">AI Assistant · Always on</span>
            </div>
          </div>
          <button
            className="ml-auto p-2 rounded-full glass"
            aria-label="Read response aloud (text to speech)"
            title="Read aloud"
          >
            <Volume2 size={16} className="text-slate-400" aria-hidden="true" />
          </button>
        </div>
      </div>

      {/* Messages */}
      <div
        className="flex-1 overflow-y-auto px-4 py-4 flex flex-col gap-4"
        role="log"
        aria-label="ARIA conversation"
        aria-live="polite"
      >
        {/* Starter prompts (shown until first user message) */}
        {messages.length === 1 && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            transition={{ delay: 0.4 }}
            className="flex flex-col gap-2"
          >
            <p className="text-xs text-slate-500 text-center">Try asking:</p>
            {STARTER_PROMPTS.map((prompt, i) => (
              <button
                key={i}
                onClick={() => handleSend(prompt)}
                className="glass rounded-xl px-4 py-3 text-sm text-slate-300 hover:text-white text-left transition-colors"
              >
                {prompt}
              </button>
            ))}
          </motion.div>
        )}

        {messages.map(msg => (
          <MessageBubble key={msg.id} msg={msg} />
        ))}

        {isTyping && (
          <div className="flex items-center gap-3">
            <div className="w-8 h-8 rounded-full bg-gradient-to-br from-violet-600 to-blue-600 flex items-center justify-center shrink-0">
              <Bot size={14} className="text-white" aria-hidden="true" />
            </div>
            <div className="glass rounded-2xl rounded-tl-sm px-4 py-3">
              <TypingDots />
            </div>
          </div>
        )}

        <div ref={bottomRef} />
      </div>

      {/* Input bar */}
      <div className="glass-dark border-t border-white/10 px-4 pb-4 pt-3 safe-bottom shrink-0">
        <div className="flex items-end gap-2">
          {/* Image attach button */}
          <button
            className="p-2.5 rounded-xl glass transition-colors text-slate-400 hover:text-white shrink-0"
            aria-label="Attach an image"
            title="Attach image"
          >
            <ImagePlus size={18} aria-hidden="true" />
          </button>

          {/* Text area */}
          <textarea
            ref={inputRef}
            value={input}
            onChange={e => setInput(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="Ask ARIA anything…"
            disabled={isTyping}
            rows={1}
            className="
              flex-1 resize-none rounded-2xl glass text-sm text-white
              placeholder-slate-500 px-4 py-3
              focus:outline-none focus:border-violet-500/60
              disabled:opacity-50 transition-colors
              min-h-[44px] max-h-32
            "
            style={{ height: 'auto' }}
            onInput={e => {
              const el = e.currentTarget;
              el.style.height = 'auto';
              el.style.height = `${Math.min(el.scrollHeight, 128)}px`;
            }}
            aria-label="Message ARIA"
          />

          {/* Send / Mic button */}
          {input.trim() ? (
            <motion.button
              whileTap={{ scale: 0.92 }}
              onClick={() => handleSend(input)}
              disabled={isTyping}
              className="p-3 rounded-2xl bg-violet-600 hover:bg-violet-500 transition-colors shrink-0 disabled:opacity-50"
              aria-label="Send message"
            >
              {isTyping
                ? <Loader2 size={18} className="text-white animate-spin" aria-hidden="true" />
                : <Send size={18} className="text-white" aria-hidden="true" />
              }
            </motion.button>
          ) : (
            <motion.button
              whileTap={{ scale: 0.92 }}
              className="p-3 rounded-2xl glass shrink-0"
              aria-label="Voice input"
            >
              <Mic size={18} className="text-violet-400" aria-hidden="true" />
            </motion.button>
          )}
        </div>

        <p className="text-[10px] text-slate-600 text-center mt-2">
          ARIA speaks 50+ languages · AI responses may contain errors
        </p>
      </div>
    </div>
  );
}
