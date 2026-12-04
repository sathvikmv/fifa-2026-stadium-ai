/**
 * StadiumIQ Fan App — Home Page
 * Shows match day summary, quick links, and personalised welcome.
 */
import { motion } from 'framer-motion';
import { useQuery } from '@tanstack/react-query';
import {
  MessageCircle, Map, Car, Leaf, Trophy,
  Thermometer, Users, Clock, ChevronRight, Zap,
} from 'lucide-react';
import { fanApi } from '../api/client';
import { VENUE_ID } from '../hooks/useVenue';

type Tab = 'home' | 'chat' | 'match' | 'map' | 'more';

interface HomePageProps {
  onNavigate: (tab: Tab) => void;
}

function QuickCard({
  icon: Icon,
  label,
  sub,
  color,
  onClick,
}: {
  icon: React.FC<{ size?: number; className?: string }>;
  label: string;
  sub: string;
  color: string;
  onClick: () => void;
}) {
  return (
    <motion.button
      whileTap={{ scale: 0.96 }}
      onClick={onClick}
      className="glass rounded-2xl p-4 flex items-center gap-4 w-full text-left"
      aria-label={label}
    >
      <div
        className="w-10 h-10 rounded-xl flex items-center justify-center shrink-0"
        style={{ background: `${color}22` }}
      >
        <Icon size={20} style={{ color }} aria-hidden="true" />
      </div>
      <div className="flex-1 min-w-0">
        <div className="text-sm font-semibold text-white">{label}</div>
        <div className="text-xs text-slate-400 mt-0.5">{sub}</div>
      </div>
      <ChevronRight size={16} className="text-slate-600 shrink-0" aria-hidden="true" />
    </motion.button>
  );
}

function MatchBanner({ venueId }: { venueId: string }) {
  const { data: match } = useQuery({
    queryKey: ['match', venueId],
    queryFn: () => fanApi.getCurrentMatch(venueId),
    refetchInterval: 15_000,
  });

  if (!match) return null;

  return (
    <motion.div
      initial={{ opacity: 0, y: -12 }}
      animate={{ opacity: 1, y: 0 }}
      className="rounded-2xl overflow-hidden relative"
      style={{
        background: 'linear-gradient(135deg, #1e1b4b 0%, #312e81 50%, #1e1b4b 100%)',
        border: '1px solid rgba(139,92,246,0.3)',
      }}
    >
      {/* Decorative pitch lines */}
      <div
        className="absolute inset-0 opacity-10"
        style={{
          backgroundImage: 'repeating-linear-gradient(90deg, transparent, transparent 49%, rgba(255,255,255,0.5) 49%, rgba(255,255,255,0.5) 51%)',
          backgroundSize: '100px 100%',
        }}
      />

      <div className="relative p-5">
        <div className="flex items-center justify-between text-xs text-violet-300 mb-3">
          <span className="font-medium uppercase tracking-wider">
            {match.status === 'live' ? `🔴 LIVE ${match.minute ? `· ${match.minute}'` : ''}` :
             match.status === 'halftime' ? '⏸ Half Time' :
             match.status === 'finished' ? 'Full Time' : 'Today'}
          </span>
          <span className="opacity-70">Group Stage</span>
        </div>

        <div className="flex items-center justify-between gap-3">
          <div className="flex-1 text-center">
            <div className="text-2xl font-bold text-white leading-none">
              {match.home_team?.substring(0, 3).toUpperCase() ?? 'HOME'}
            </div>
            <div className="text-xs text-slate-400 mt-1">{match.home_team}</div>
          </div>

          <div className="flex flex-col items-center gap-1">
            <div className="text-4xl font-black text-white tracking-tight">
              {match.home_score} – {match.away_score}
            </div>
            {match.attendance && (
              <div className="flex items-center gap-1 text-[11px] text-slate-400">
                <Users size={10} aria-hidden="true" />
                {match.attendance.toLocaleString()}
              </div>
            )}
          </div>

          <div className="flex-1 text-center">
            <div className="text-2xl font-bold text-white leading-none">
              {match.away_team?.substring(0, 3).toUpperCase() ?? 'AWAY'}
            </div>
            <div className="text-xs text-slate-400 mt-1">{match.away_team}</div>
          </div>
        </div>

        {/* Latest event pill */}
        {match.events && match.events.length > 0 && (
          <div className="mt-4 flex items-center gap-2 bg-white/10 rounded-xl px-3 py-2">
            <span className="text-[11px] text-slate-300">
              ⚽ {match.events[match.events.length - 1].minute}' —{' '}
              <strong>{match.events[match.events.length - 1].player_name}</strong>{' '}
              ({match.events[match.events.length - 1].team})
            </span>
          </div>
        )}
      </div>
    </motion.div>
  );
}

function WeatherStrip({ venueId }: { venueId: string }) {
  const { data: weather } = useQuery({
    queryKey: ['weather', venueId],
    queryFn: () => fanApi.getWeather(venueId),
    refetchInterval: 300_000,
  });

  if (!weather) return null;

  const heatColor =
    weather.heat_stress_risk === 'extreme' ? 'text-red-400' :
    weather.heat_stress_risk === 'high'    ? 'text-orange-400' :
    weather.heat_stress_risk === 'moderate'? 'text-yellow-400' : 'text-green-400';

  return (
    <div className="glass rounded-2xl px-4 py-3 flex items-center justify-between">
      <div className="flex items-center gap-2">
        <Thermometer size={16} className="text-blue-400" aria-hidden="true" />
        <span className="text-sm text-white font-medium">{weather.temperature_c.toFixed(0)}°C</span>
        <span className="text-xs text-slate-400 capitalize">{weather.condition}</span>
      </div>
      <div className="flex items-center gap-3 text-xs">
        {weather.heat_stress_risk !== 'low' && (
          <span className={`${heatColor} font-medium capitalize`}>
            {weather.heat_stress_risk} heat risk
          </span>
        )}
        <span className="text-slate-500">{weather.humidity_pct.toFixed(0)}% humidity</span>
      </div>
    </div>
  );
}

export function HomePage({ onNavigate }: HomePageProps) {
  return (
    <div className="flex flex-col gap-4 px-4 pt-12 pb-4">
      {/* Header */}
      <div>
        <div className="flex items-center gap-2 mb-1">
          <div className="w-8 h-8 rounded-xl bg-gradient-to-br from-violet-600 to-blue-600 flex items-center justify-center">
            <Zap size={16} className="text-white" aria-hidden="true" />
          </div>
          <span className="text-xl font-bold text-gradient">StadiumIQ</span>
        </div>
        <p className="text-sm text-slate-400 mt-1">Welcome to FIFA World Cup 2026 👋</p>
      </div>

      {/* Live match banner */}
      <MatchBanner venueId={VENUE_ID} />

      {/* Weather */}
      <WeatherStrip venueId={VENUE_ID} />

      {/* Quick actions */}
      <div className="flex flex-col gap-2">
        <h2 className="text-xs text-slate-500 uppercase tracking-wider px-1">Quick Actions</h2>

        <QuickCard
          icon={MessageCircle}
          label="Ask ARIA"
          sub="Navigation, food, rules, emergency help"
          color="#a78bfa"
          onClick={() => onNavigate('chat')}
        />
        <QuickCard
          icon={Map}
          label="Navigate Stadium"
          sub="Turn-by-turn directions to your seat"
          color="#60a5fa"
          onClick={() => onNavigate('map')}
        />
        <QuickCard
          icon={Trophy}
          label="Live Match"
          sub="Score, events, lineup, stats"
          color="#fbbf24"
          onClick={() => onNavigate('match')}
        />
        <QuickCard
          icon={Car}
          label="Parking"
          sub="Find available spaces near you"
          color="#34d399"
          onClick={() => onNavigate('more')}
        />
        <QuickCard
          icon={Leaf}
          label="Sustainability"
          sub="Today's carbon & energy score"
          color="#4ade80"
          onClick={() => onNavigate('more')}
        />
      </div>

      {/* Tip of the day */}
      <motion.div
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        transition={{ delay: 0.3 }}
        className="glass rounded-2xl p-4"
      >
        <div className="flex items-center gap-2 mb-2">
          <Clock size={14} className="text-violet-400" aria-hidden="true" />
          <span className="text-xs text-violet-400 font-semibold uppercase tracking-wider">ARIA Tip</span>
        </div>
        <p className="text-sm text-slate-300 leading-relaxed">
          Gate C has the shortest queue right now — just a 3-minute wait. Grab your
          seat and enjoy the atmosphere before kickoff!
        </p>
      </motion.div>
    </div>
  );
}
