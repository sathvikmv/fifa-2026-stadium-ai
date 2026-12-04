/**
 * StadiumIQ Fan App — Root component with client-side routing.
 * Bottom-tab navigation: Home | ARIA Chat | Match | Map | More
 */
import { useState } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { Home, MessageCircle, Trophy, Map, MoreHorizontal } from 'lucide-react';
import { HomePage }       from './components/HomePage';
import { ChatPage }       from './components/chat/ChatPage';
import { MatchPage }      from './components/match/MatchPage';
import { NavigationPage } from './components/navigation/NavigationPage';
import { MorePage }       from './components/MorePage';

type Tab = 'home' | 'chat' | 'match' | 'map' | 'more';

const TABS: { id: Tab; label: string; icon: React.FC<{ size?: number; className?: string }> }[] = [
  { id: 'home',  label: 'Home',    icon: Home },
  { id: 'chat',  label: 'ARIA',    icon: MessageCircle },
  { id: 'match', label: 'Match',   icon: Trophy },
  { id: 'map',   label: 'Navigate', icon: Map },
  { id: 'more',  label: 'More',    icon: MoreHorizontal },
];

export function App() {
  const [activeTab, setActiveTab] = useState<Tab>('home');

  return (
    <div className="flex flex-col h-[100dvh] max-w-md mx-auto bg-[#080b14] overflow-hidden">
      {/* Page content */}
      <main className="flex-1 overflow-hidden">
        <AnimatePresence mode="wait">
          <motion.div
            key={activeTab}
            initial={{ opacity: 0, x: 20 }}
            animate={{ opacity: 1, x: 0 }}
            exit={{ opacity: 0, x: -20 }}
            transition={{ duration: 0.18, ease: 'easeOut' }}
            className="h-full overflow-y-auto"
          >
            {activeTab === 'home'  && <HomePage  onNavigate={setActiveTab} />}
            {activeTab === 'chat'  && <ChatPage />}
            {activeTab === 'match' && <MatchPage />}
            {activeTab === 'map'   && <NavigationPage />}
            {activeTab === 'more'  && <MorePage />}
          </motion.div>
        </AnimatePresence>
      </main>

      {/* Bottom navigation bar */}
      <nav
        className="glass-dark border-t border-white/10 safe-bottom shrink-0"
        aria-label="Main navigation"
      >
        <div className="flex">
          {TABS.map(tab => {
            const Icon = tab.icon;
            const isActive = activeTab === tab.id;
            return (
              <button
                key={tab.id}
                onClick={() => setActiveTab(tab.id)}
                className="flex-1 flex flex-col items-center gap-1 py-3 transition-all"
                aria-label={tab.label}
                aria-current={isActive ? 'page' : undefined}
              >
                <motion.div
                  animate={{ scale: isActive ? 1.15 : 1 }}
                  transition={{ type: 'spring', stiffness: 400, damping: 20 }}
                >
                  <Icon
                    size={20}
                    className={isActive ? 'text-violet-400' : 'text-slate-500'}
                    aria-hidden="true"
                  />
                </motion.div>
                <span
                  className={`text-[10px] font-medium transition-colors ${
                    isActive ? 'text-violet-400' : 'text-slate-500'
                  }`}
                >
                  {tab.label}
                </span>
                {isActive && (
                  <motion.div
                    layoutId="tab-indicator"
                    className="absolute bottom-0 w-8 h-0.5 bg-violet-500 rounded-full"
                  />
                )}
              </button>
            );
          })}
        </div>
      </nav>
    </div>
  );
}
