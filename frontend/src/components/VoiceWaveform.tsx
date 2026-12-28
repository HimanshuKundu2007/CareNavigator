import React, { useEffect, useState } from 'react';

interface VoiceWaveformProps {
  levels: number[];
  isListening: boolean;
  isSpeaking: boolean;
}

/**
 * Renders real microphone frequency levels while listening,
 * subtle animated cadence bars while SpeechSynthesis is actively speaking,
 * and flat resting bars when idle. Never fakes listening activity.
 */
export const VoiceWaveform: React.FC<VoiceWaveformProps> = ({
  levels,
  isListening,
  isSpeaking,
}) => {
  const [ttsPhase, setTtsPhase] = useState(0);

  useEffect(() => {
    if (!isSpeaking) return;
    const id = window.setInterval(() => setTtsPhase((p) => p + 1), 110);
    return () => window.clearInterval(id);
  }, [isSpeaking]);

  const bars = levels.map((lvl, idx) => {
    if (isListening) {
      return Math.max(10, Math.min(100, Math.round(lvl * 100)));
    }
    if (isSpeaking) {
      const wave = 0.35 + 0.55 * Math.abs(Math.sin((ttsPhase + idx * 0.7) * 0.85));
      return Math.round(wave * 90);
    }
    return 10;
  });

  const barColor = isListening
    ? 'bg-rose-500'
    : isSpeaking
    ? 'bg-[#2563eb]'
    : 'bg-blue-200';

  return (
    <div
      className="flex items-center justify-center gap-1.5 h-16 px-4 rounded-xl bg-white border border-blue-100"
      aria-label={isListening ? 'Microphone active waveform' : isSpeaking ? 'AI speaking waveform' : 'Idle waveform'}
    >
      {bars.map((height, i) => (
        <div
          key={i}
          className={`w-1.5 rounded-full transition-all duration-100 ${barColor}`}
          style={{ height: `${height}%` }}
        />
      ))}
    </div>
  );
};

