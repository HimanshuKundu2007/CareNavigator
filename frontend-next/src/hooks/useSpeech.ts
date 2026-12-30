import { useCallback, useEffect, useRef, useState } from 'react';

type MicPermission = 'prompt' | 'granted' | 'denied' | 'unsupported';

interface SpeechRecognitionInstance {
  lang: string;
  continuous: boolean;
  interimResults: boolean;
  onstart: (() => void) | null;
  onend: (() => void) | null;
  onerror: ((event: { error: string }) => void) | null;
  onresult: ((event: {
    resultIndex: number;
    results: ArrayLike<{
      isFinal: boolean;
      [index: number]: { transcript: string };
    }>;
  }) => void) | null;
  start: () => void;
  stop: () => void;
  abort: () => void;
}

declare global {
  interface Window {
    SpeechRecognition?: new () => SpeechRecognitionInstance;
    webkitSpeechRecognition?: new () => SpeechRecognitionInstance;
  }
}

export function useSpeech(language: string) {
  const [isSupported, setIsSupported] = useState(false);
  const [ttsSupported, setTtsSupported] = useState(false);
  const [micPermission, setMicPermission] = useState<MicPermission>('prompt');
  const [isListening, setIsListening] = useState(false);
  const [isSpeaking, setIsSpeaking] = useState(false);
  const [interimTranscript, setInterimTranscript] = useState('');
  const [audioLevels, setAudioLevels] = useState<number[]>(new Array(16).fill(0.08));
  const [speechError, setSpeechError] = useState<string | null>(null);

  const recognitionRef = useRef<SpeechRecognitionInstance | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const audioCtxRef = useRef<AudioContext | null>(null);
  const rafRef = useRef<number | null>(null);

  useEffect(() => {
    const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    setIsSupported(Boolean(Recognition));
    if (!Recognition) {
      setMicPermission('unsupported');
    }
    setTtsSupported('speechSynthesis' in window);
  }, []);

  const stopAudioMonitor = useCallback(() => {
    if (rafRef.current) {
      cancelAnimationFrame(rafRef.current);
      rafRef.current = null;
    }
    if (audioCtxRef.current) {
      audioCtxRef.current.close().catch(() => {});
      audioCtxRef.current = null;
    }
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((t) => t.stop());
      streamRef.current = null;
    }
    setAudioLevels(new Array(16).fill(0.08));
  }, []);

  const startAudioMonitor = useCallback(async (): Promise<boolean> => {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      streamRef.current = stream;
      setMicPermission('granted');

      const AudioCtx = window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
      const ctx = new AudioCtx();
      audioCtxRef.current = ctx;
      const analyser = ctx.createAnalyser();
      analyser.fftSize = 64;
      const source = ctx.createMediaStreamSource(stream);
      source.connect(analyser);

      const data = new Uint8Array(analyser.frequencyBinCount);
      const tick = () => {
        analyser.getByteFrequencyData(data);
        const bars: number[] = [];
        const step = Math.max(1, Math.floor(data.length / 16));
        for (let i = 0; i < 16; i++) {
          const val = (data[i * step] || 0) / 255;
          bars.push(Math.max(0.1, val));
        }
        setAudioLevels(bars);
        rafRef.current = requestAnimationFrame(tick);
      };
      rafRef.current = requestAnimationFrame(tick);
      return true;
    } catch {
      setMicPermission('denied');
      setSpeechError('Microphone permission denied or unavailable. You can use the text input fallback below.');
      return false;
    }
  }, []);

  const stopListening = useCallback(() => {
    if (recognitionRef.current) {
      try {
        recognitionRef.current.stop();
      } catch {
        // ignore
      }
      recognitionRef.current = null;
    }
    setIsListening(false);
    setInterimTranscript('');
    stopAudioMonitor();
  }, [stopAudioMonitor]);

  const startListening = useCallback(
    async (onFinalTranscript: (text: string) => void) => {
      setSpeechError(null);
      const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
      if (!Recognition) {
        setSpeechError('Speech recognition is not supported in this browser. Please use Chrome/Edge or the text input below.');
        return;
      }

      // Stop any ongoing TTS so mic doesn't hear itself
      if ('speechSynthesis' in window) {
        window.speechSynthesis.cancel();
        setIsSpeaking(false);
      }

      const micOk = await startAudioMonitor();
      if (!micOk) return;

      const rec = new Recognition();
      rec.lang = language.toLowerCase() === 'hindi' ? 'hi-IN' : 'en-IN';
      rec.continuous = false;
      rec.interimResults = true;

      let finalCaptured = '';

      rec.onstart = () => {
        setIsListening(true);
        setInterimTranscript('');
      };

      rec.onresult = (event) => {
        let interim = '';
        for (let i = event.resultIndex; i < event.results.length; i++) {
          const res = event.results[i];
          const text = res[0]?.transcript || '';
          if (res.isFinal) {
            finalCaptured += ` ${text}`;
          } else {
            interim += text;
          }
        }
        setInterimTranscript((finalCaptured + ' ' + interim).trim());
      };

      rec.onerror = (event) => {
        if (event.error === 'not-allowed' || event.error === 'service-not-allowed') {
          setMicPermission('denied');
          setSpeechError('Microphone access was blocked. Allow microphone permission or type your message below.');
        } else if (event.error !== 'aborted' && event.error !== 'no-speech') {
          setSpeechError(`Speech recognition error: ${event.error}`);
        }
        setIsListening(false);
        stopAudioMonitor();
      };

      rec.onend = () => {
        setIsListening(false);
        stopAudioMonitor();
        const trimmed = finalCaptured.trim();
        setInterimTranscript('');
        if (trimmed) {
          onFinalTranscript(trimmed);
        }
      };

      recognitionRef.current = rec;
      try {
        rec.start();
      } catch (err) {
        setSpeechError(`Could not start microphone: ${String(err)}`);
        setIsListening(false);
        stopAudioMonitor();
      }
    },
    [language, startAudioMonitor, stopAudioMonitor]
  );

  const speak = useCallback(
    (text: string, langOverride?: string) => {
      if (!('speechSynthesis' in window) || !text.trim()) return;
      window.speechSynthesis.cancel();

      const utterance = new SpeechSynthesisUtterance(text);
      const targetLang = (langOverride || language).toLowerCase() === 'hindi' ? 'hi-IN' : 'en-IN';
      utterance.lang = targetLang;
      utterance.rate = 0.98;
      utterance.pitch = 1;

      const voices = window.speechSynthesis.getVoices();
      const exactVoice =
        voices.find((v) => v.lang.toLowerCase() === targetLang.toLowerCase()) ||
        voices.find((v) => v.lang.toLowerCase().startsWith(targetLang.split('-')[0])) ||
        voices.find((v) => v.lang.toLowerCase().startsWith('en'));
      if (exactVoice) {
        utterance.voice = exactVoice;
      }

      utterance.onstart = () => setIsSpeaking(true);
      utterance.onend = () => setIsSpeaking(false);
      utterance.onerror = () => setIsSpeaking(false);

      window.speechSynthesis.speak(utterance);
    },
    [language]
  );

  const stopSpeaking = useCallback(() => {
    if ('speechSynthesis' in window) {
      window.speechSynthesis.cancel();
    }
    setIsSpeaking(false);
  }, []);

  useEffect(() => {
    return () => {
      stopListening();
      stopSpeaking();
    };
  }, [stopListening, stopSpeaking]);

  return {
    isSupported,
    ttsSupported,
    micPermission,
    isListening,
    isSpeaking,
    interimTranscript,
    audioLevels,
    speechError,
    setSpeechError,
    startListening,
    stopListening,
    speak,
    stopSpeaking,
  };
}

