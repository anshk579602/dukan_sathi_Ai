import React, { useState, useEffect, useRef, useCallback } from 'react';
import {
  Mic,
  MicOff,
  Sparkles,
  CheckCircle2,
  AlertTriangle,
  XCircle,
  Edit3,
  Trash2,
  RotateCcw,
  Send,
  Volume2,
  VolumeX,
  ArrowRight,
  UserCheck,
  Package,
  IndianRupee,
  Copy,
  Zap,
  Undo2,
  CloudOff,
} from 'lucide-react';
import { useQueryClient, useQuery } from '@tanstack/react-query';
import {
  voiceApi,
  customersApi,
  inventoryApi,
  transactionsApi,
  reportsApi,
  extractErrorMessage,
} from '../../services/api';
import type {
  VoiceUIState,
  ParsedVoiceAction,
  VoiceParseResponse,
  VoiceExecuteResponse,
  VoiceIntent,
} from '../../types';
import { useAuth } from '../../context/AuthContext';
import { useToast } from '../../context/ToastContext';
import { formatINR, BrandLogo } from '../ui/CommonUI';

const STORE_MODE_PRESETS: Record<string, { label: string; command: string }[]> = {
  kirana: [
    {
      label: '🔥 3-in-1 Kirana (Udhaar + Jama + Low Stock)',
      command:
        'Ramesh ke khaate mein 250 rupaye chini aur dal ke likh do, Aman ne aaj 100 rupaye udhaar wapas diye, aur pyaj ka stock kam hai.',
    },
    {
      label: '📝 Add Udhaar (Ramesh +₹250)',
      command: 'Ramesh ko 250 rupaye ka samaan udhaar diya.',
    },
    {
      label: '💵 Repayment (Aman -₹100 UPI)',
      command: 'Aman ne 100 rupaye upi se wapas diye.',
    },
    {
      label: '📦 Restock (Chini +10 kg)',
      command: 'Chini ka stock 10 kilo aaya hai.',
    },
    {
      label: '⚠️ Low Stock (Milk)',
      command: 'Milk ka stock kam hai.',
    },
    {
      label: '📊 Daily Hisaab Suno',
      command: 'Aaj kitni sale hui?',
    },
    {
      label: '📒 Customer Balance (Ramesh)',
      command: 'Ramesh ka total udhaar kitna hai?',
    },
    {
      label: '🧾 Voice PDF Receipt on WhatsApp (Ramesh)',
      command: 'Ramesh ko whatsapp par receipt bhejo.',
    },
    {
      label: '📊 Voice Open MS Excel File',
      command: 'Excel file kholo.',
    },
    {
      label: '↩️ Voice Undo Last Entry',
      command: 'Pichli entry undo karo.',
    },
    {
      label: '⚠️ Voice Low-Stock Check',
      command: 'Kaunsa maal kam hai?',
    },
  ],
  sabzi: [
    {
      label: '🔥 3-in-1 Sabzi (Udhaar + Jama + Low Stock)',
      command:
        'Raju ke khaate mein 120 rupaye tamatar aur aloo ke likh do, Meena ne 50 rupaye wapas diye, aur hari mirch ka stock kam hai.',
    },
    {
      label: '📝 Sabzi Udhaar (Raju +₹80)',
      command: 'Raju ko 80 rupaye tamatar udhaar diya.',
    },
    {
      label: '💵 Sabzi Jama (Kanta -₹100)',
      command: 'Kanta ne 100 rupaye wapas diye.',
    },
    {
      label: '🧾 Voice PDF Receipt on WhatsApp (Raju)',
      command: 'Raju ko whatsapp par receipt bhejo.',
    },
    {
      label: '📊 Voice Open MS Excel File',
      command: 'Excel file kholo.',
    },
    {
      label: '↩️ Voice Undo Last Entry',
      command: 'Pichli entry undo karo.',
    },
  ],
  cafe: [
    {
      label: '🔥 3-in-1 Cafe (Udhaar + Jama + Low Stock)',
      command:
        'Rahul ke khaate mein 140 rupaye chai aur maggi ke likh do, Priya ne 90 rupaye wapas diye, aur maggi ka stock kam hai.',
    },
    {
      label: '📝 Cafe Udhaar (Rahul +₹60)',
      command: 'Rahul ko 60 rupaye chai aur samosa udhaar diya.',
    },
    {
      label: '💵 UPI Repayment (Vikash -₹100)',
      command: 'Vikash ne 100 rupaye upi se wapas diye.',
    },
    {
      label: '🧾 Voice PDF Receipt on WhatsApp (Rahul)',
      command: 'Rahul ko whatsapp par receipt bhejo.',
    },
    {
      label: '📊 Voice Open MS Excel File',
      command: 'Excel file kholo.',
    },
    {
      label: '↩️ Voice Undo Last Entry',
      command: 'Pichli entry undo karo.',
    },
  ],
};

const STATE_METADATA: Record<
  VoiceUIState,
  { badge: string; title: string; colorClass: string; dotClass: string }
> = {
  idle: {
    badge: '1 • Idle / Ready to Listen',
    title: 'Mic ya Push-to-Talk dabayein aur Hindi, Hinglish ya English mein bolein',
    colorClass: 'bg-gray-100 text-[#17211B] border-[#E5E7EB]',
    dotClass: 'bg-gray-400',
  },
  listening: {
    badge: '2 • Listening Live (Sun Raha Hoon...)',
    title: 'Boliye... Bolna khatam hote hi apne aap save hoga aur AI bolkar sunayega!',
    colorClass: 'bg-red-50 text-[#DC2626] border-red-200',
    dotClass: 'bg-[#DC2626] animate-ping',
  },
  processing: {
    badge: '3 • AI Processing',
    title: 'Splitting compound command & extracting customer, items & amounts...',
    colorClass: 'bg-[#FEF3C7] text-[#D97706] border-amber-200',
    dotClass: 'bg-[#F59E0B] animate-pulse',
  },
  recognized: {
    badge: '4 • Command Recognized',
    title: 'Speech converted & structured actions identified',
    colorClass: 'bg-[#DCFCE7] text-[#166534] border-green-200',
    dotClass: 'bg-[#166534]',
  },
  needs_clarification: {
    badge: '5 • Smart Confirmation Needed',
    title: 'Uncertain field highlighted below — select or enter missing detail to commit safely',
    colorClass: 'bg-[#FEF3C7] text-[#D97706] border-amber-300',
    dotClass: 'bg-[#D97706]',
  },
  awaiting_confirmation: {
    badge: '6 • Awaiting Confirmation',
    title: 'Review Live Parsed Action Card & confirm to commit',
    colorClass: 'bg-[#DCFCE7] text-[#166534] border-green-300',
    dotClass: 'bg-[#166534]',
  },
  executing: {
    badge: '7 • Executing Updates',
    title: 'Updating Ledger, Stock & Live Excel Workbook...',
    colorClass: 'bg-emerald-50 text-[#166534] border-emerald-200',
    dotClass: 'bg-[#166534] animate-spin',
  },
  success: {
    badge: '8 • Committed & Synced to Excel',
    title: 'Ledger, Stock & Excel File Updated! (Use Real Undo below to reverse if needed)',
    colorClass: 'bg-[#DCFCE7] text-[#15803D] border-green-300',
    dotClass: 'bg-[#15803D]',
  },
  error: {
    badge: '9 • Error / Saved to Pending Queue',
    title: 'Could not complete immediately. Saved to local pending queue for retry.',
    colorClass: 'bg-red-50 text-[#DC2626] border-red-200',
    dotClass: 'bg-[#DC2626]',
  },
};

const INTENT_LABELS: Record<VoiceIntent, { label: string; badgeClass: string }> = {
  credit_sale: { label: 'Add Udhaar (Credit Sale)', badgeClass: 'bg-amber-100 text-[#D97706]' },
  repayment: { label: 'Repayment (Jama / Wapas)', badgeClass: 'bg-[#DCFCE7] text-[#15803D]' },
  cash_sale: { label: 'Cash / UPI Sale', badgeClass: 'bg-emerald-100 text-[#166534]' },
  low_stock_alert: { label: 'Low-Stock Alert', badgeClass: 'bg-red-100 text-[#DC2626]' },
  stock_update: { label: 'Restock / Stock Update', badgeClass: 'bg-blue-100 text-blue-700' },
  expense: { label: 'Business Expense', badgeClass: 'bg-purple-100 text-purple-700' },
  query_sales: { label: 'Daily Hisaab Summary', badgeClass: 'bg-gray-100 text-[#17211B]' },
  query_customer_udhaar: { label: 'Customer Balance Check', badgeClass: 'bg-gray-100 text-[#17211B]' },
  query_expenses: { label: 'Expense Inquiry', badgeClass: 'bg-gray-100 text-[#17211B]' },
  query_low_stock: { label: 'Low-Stock Check', badgeClass: 'bg-amber-100 text-[#D97706]' },
  draft_payment_reminder: { label: 'WhatsApp Receipt / Reminder', badgeClass: 'bg-teal-100 text-teal-800' },
  send_whatsapp_receipt: { label: 'WhatsApp PDF Receipt Sent', badgeClass: 'bg-teal-100 text-teal-800' },
  open_excel_file: { label: 'Open Live MS Excel', badgeClass: 'bg-[#DCFCE7] text-[#166534]' },
  undo_last_transaction: { label: 'Voice Undo Last Entry', badgeClass: 'bg-red-100 text-[#DC2626]' },
  switch_store_mode: { label: 'Switch Store Mode', badgeClass: 'bg-blue-100 text-blue-700' },
  navigate_page: { label: 'Voice Page Navigation', badgeClass: 'bg-gray-100 text-[#17211B]' },
};

export const VoiceAssistantPanel: React.FC<{
  compact?: boolean;
  autoStartMic?: boolean;
  onSuccessCallback?: () => void;
}> = ({ compact = false, autoStartMic = false, onSuccessCallback }) => {
  const queryClient = useQueryClient();
  const { activeShop } = useAuth();
  const { showToast } = useToast();

  const [uiState, setUiState] = useState<VoiceUIState>('idle');
  const [transcript, setTranscript] = useState<string>('');
  // Default to en-IN (Indian English / Hinglish) as it has the fastest & most reliable recognition in Windows Chrome/Edge
  const [langHint, setLangHint] = useState<string>('en-IN');
  const [directExecuteMode] = useState<boolean>(false);
  const [ttsEnabled, setTtsEnabled] = useState<boolean>(true);
  const [isSpeaking, setIsSpeaking] = useState<boolean>(false);
  const [spokenResponseText, setSpokenResponseText] = useState<string>('');
  const [ttsEngineLabel, setTtsEngineLabel] = useState<string>('ElevenLabs / Neural HD Voice');
  const [showElevenLabsConfig, setShowElevenLabsConfig] = useState<boolean>(false);
  const [elevenLabsKeyInput, setElevenLabsKeyInput] = useState<string>(
    () => localStorage.getItem('dukaansathi_elevenlabs_key') || ''
  );
  const [elevenLabsVoiceId, setElevenLabsVoiceId] = useState<string>(
    () => localStorage.getItem('dukaansathi_elevenlabs_voice') || '21m00Tcm4TlvDq8ikWAM'
  );
  const [micLevel, setMicLevel] = useState<number>(0);
  const [reversingTxId, setReversingTxId] = useState<string | null>(null);
  const [undoneIds, setUndoneIds] = useState<string[]>([]);
  const [pendingQueue, setPendingQueue] = useState<string[]>(() => {
    try {
      return JSON.parse(localStorage.getItem('dukaansathi_pending_voice_queue') || '[]');
    } catch {
      return [];
    }
  });

  const [parseResult, setParseResult] = useState<VoiceParseResponse | null>(null);
  const [editableActions, setEditableActions] = useState<ParsedVoiceAction[]>([]);
  const [editingActionId, setEditingActionId] = useState<string | null>(null);
  const [execResult, setExecResult] = useState<VoiceExecuteResponse | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [idempotencyKey, setIdempotencyKey] = useState<string>('');

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const recognitionRef = useRef<any>(null);
  const transcriptRef = useRef<string>('');
  const silenceTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const voicesRef = useRef<SpeechSynthesisVoice[]>([]);
  const mediaStreamRef = useRef<MediaStream | null>(null);
  const audioContextRef = useRef<AudioContext | null>(null);
  const animFrameRef = useRef<number | null>(null);

  const categoryLower = (activeShop?.category || '').toLowerCase();
  const activeModeKey =
    categoryLower.includes('sabzi') || categoryLower.includes('vegetable')
      ? 'sabzi'
      : categoryLower.includes('cafe') || categoryLower.includes('tea')
      ? 'cafe'
      : 'kirana';
  const currentPresets = STORE_MODE_PRESETS[activeModeKey] || STORE_MODE_PRESETS.kirana;

  const { data: customers = [] } = useQuery({
    queryKey: ['customers'],
    queryFn: () => customersApi.list(),
  });

  const { data: products = [] } = useQuery({
    queryKey: ['products'],
    queryFn: () => inventoryApi.list(),
  });

  const stopAudioMeter = useCallback(() => {
    if (animFrameRef.current) {
      cancelAnimationFrame(animFrameRef.current);
      animFrameRef.current = null;
    }
    if (mediaStreamRef.current) {
      mediaStreamRef.current.getTracks().forEach((t) => t.stop());
      mediaStreamRef.current = null;
    }
    if (audioContextRef.current) {
      try {
        void audioContextRef.current.close();
      } catch {
        // ignore
      }
      audioContextRef.current = null;
    }
    setMicLevel(0);
  }, []);

  useEffect(() => {
    if (typeof window !== 'undefined' && 'speechSynthesis' in window) {
      const loadVoices = () => {
        voicesRef.current = window.speechSynthesis.getVoices();
      };
      loadVoices();
      window.speechSynthesis.onvoiceschanged = loadVoices;
    }
    return () => {
      if (silenceTimerRef.current) clearTimeout(silenceTimerRef.current);
      stopAudioMeter();
      if (recognitionRef.current) {
        try {
          recognitionRef.current.stop();
        } catch {
          // ignore
        }
      }
    };
  }, [stopAudioMeter]);

  const savePendingQueue = (nextQueue: string[]) => {
    setPendingQueue(nextQueue);
    try {
      localStorage.setItem('dukaansathi_pending_voice_queue', JSON.stringify(nextQueue));
    } catch {
      // ignore
    }
  };

  const audioPlayerRef = useRef<HTMLAudioElement | null>(null);

  // ElevenLabs Multilingual v2 / Neural HD MP3 Audio Player ONLY (No duplicate robotic voice!)
  const speakFeedback = useCallback(
    async (text: string, force = false) => {
      if (!text || (!ttsEnabled && !force)) return;
      const cleanForSpeech = text.replace(/₹/g, ' rupaye ');
      setSpokenResponseText(text);

      // Stop any currently playing audio or old browser speechSynthesis
      if (audioPlayerRef.current) {
        try {
          audioPlayerRef.current.pause();
          audioPlayerRef.current.currentTime = 0;
          audioPlayerRef.current = null;
        } catch {
          // ignore
        }
      }
      if (typeof window !== 'undefined' && 'speechSynthesis' in window) {
        try {
          window.speechSynthesis.cancel();
        } catch {
          // ignore
        }
      }

      if (typeof voiceApi.fetchTtsAudioBlob === 'function') {
        try {
          setIsSpeaking(true);
          const savedKey = localStorage.getItem('dukaansathi_elevenlabs_key') || undefined;
          const savedVoice = localStorage.getItem('dukaansathi_elevenlabs_voice') || undefined;
          const { blob, engine } = await voiceApi.fetchTtsAudioBlob(
            cleanForSpeech,
            savedKey,
            savedVoice
          );
          setTtsEngineLabel(
            engine === 'elevenlabs_multilingual_v2'
              ? 'ElevenLabs Multilingual v2 HD'
              : 'ElevenLabs / Neural HD Voice'
          );
          const audioUrl = URL.createObjectURL(blob);
          const audio = new Audio(audioUrl);
          audioPlayerRef.current = audio;
          audio.onended = () => {
            setIsSpeaking(false);
            URL.revokeObjectURL(audioUrl);
          };
          audio.onerror = () => {
            setIsSpeaking(false);
            URL.revokeObjectURL(audioUrl);
          };
          await audio.play();
        } catch {
          setIsSpeaking(false);
        }
      }
    },
    [ttsEnabled]
  );

  const refreshAllShopQueries = useCallback(() => {
    void queryClient.invalidateQueries({ queryKey: ['dailyReport'] });
    void queryClient.invalidateQueries({ queryKey: ['customers'] });
    void queryClient.invalidateQueries({ queryKey: ['products'] });
    void queryClient.invalidateQueries({ queryKey: ['transactions'] });
    void queryClient.invalidateQueries({ queryKey: ['expenses'] });
    void queryClient.invalidateQueries({ queryKey: ['voiceHistory'] });
    void queryClient.invalidateQueries({ queryKey: ['salesReport'] });
    void queryClient.invalidateQueries({ queryKey: ['udhaarReport'] });
    void queryClient.invalidateQueries({ queryKey: ['excelPreview'] });
    void queryClient.invalidateQueries({ queryKey: ['excelStatus'] });
    onSuccessCallback?.();
  }, [queryClient, onSuccessCallback]);

  const handleDirectSpeakAndExecute = useCallback(
    async (textToRun?: string) => {
      const cleanText = (textToRun ?? transcriptRef.current ?? transcript).trim();
      if (!cleanText) {
        showToast('warning', 'Kuch Boliye', 'Mic dabayein ya command likhein.');
        return;
      }
      setTranscript(cleanText);
      transcriptRef.current = cleanText;
      setErrorMessage(null);
      setExecResult(null);
      setUndoneIds([]);
      setUiState('executing');

      try {
        const res = await voiceApi.directExecute(cleanText, langHint);
        setParseResult(res.parsed);
        setEditableActions(res.parsed.actions);

        if (res.status === 'needs_clarification' || !res.executed) {
          setUiState('needs_clarification');
          void speakFeedback(res.tts_message, false);
          return;
        }

        setExecResult(res.executed);
        setUiState('success');
        void speakFeedback(res.tts_message, false);
        showToast('success', 'Hisaab & Excel Updated!', res.tts_message);
        refreshAllShopQueries();

        // Execute any client-side actions (e.g., browser PDF receipt download or store mode refresh)
        for (const r of res.executed.results) {
          if (r.client_action?.type === 'download_receipt_pdf') {
            void reportsApi.sendWhatsAppReceiptDocument({
              customer_name: String(r.client_action.customer_name || 'Customer'),
              customer_phone: String(r.client_action.customer_phone || ''),
              receipt_type: 'Voice Generated Official Khata Receipt',
              amount: Number(r.client_action.amount || 0),
              total_credit: Number(r.client_action.total_credit || 0),
              total_repaid: Number(r.client_action.total_repaid || 0),
              current_balance: Number(r.client_action.current_balance || 0),
              open_whatsapp: false,
            });
          }
        }
      } catch (err) {
        setUiState('error');
        const msg = extractErrorMessage(err);
        setErrorMessage(msg);
        void speakFeedback(`Galti hui: ${msg}`, false);
      }
    },
    [transcript, langHint, speakFeedback, showToast, refreshAllShopQueries]
  );

  const startAudioLevelMeter = async () => {
    try {
      if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) return;
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      mediaStreamRef.current = stream;
      // eslint-disable-next-line @typescript-eslint/no-explicit-any
      const AudioCtx = window.AudioContext || (window as any).webkitAudioContext;
      if (!AudioCtx) return;
      const ctx = new AudioCtx();
      audioContextRef.current = ctx;
      const source = ctx.createMediaStreamSource(stream);
      const analyser = ctx.createAnalyser();
      analyser.fftSize = 64;
      source.connect(analyser);
      const dataArray = new Uint8Array(analyser.frequencyBinCount);

      const tick = () => {
        analyser.getByteFrequencyData(dataArray);
        const avg = dataArray.reduce((a, b) => a + b, 0) / dataArray.length;
        setMicLevel(Math.min(100, Math.round((avg / 128) * 100)));
        animFrameRef.current = requestAnimationFrame(tick);
      };
      tick();
    } catch {
      // ignore if meter fails
    }
  };

  const startListening = useCallback(() => {
    setErrorMessage(null);
    setExecResult(null);
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const SpeechRecognition = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
    if (!SpeechRecognition) {
      showToast(
        'info',
        'Browser Speech Recognition Unavailable',
        'Please use Google Chrome or Microsoft Edge for live voice recognition, or tap a command chip below.'
      );
      return;
    }

    try {
      if (recognitionRef.current) {
        try {
          recognitionRef.current.abort();
        } catch {
          // ignore
        }
      }

      void startAudioLevelMeter();

      const recognition = new SpeechRecognition();
      recognition.lang = langHint;
      recognition.interimResults = true;
      recognition.continuous = false;
      recognition.maxAlternatives = 1;

      transcriptRef.current = '';
      setTranscript('');

      // eslint-disable-next-line @typescript-eslint/no-explicit-any
      recognition.onresult = (event: any) => {
        let combined = '';
        for (let i = 0; i < event.results.length; i++) {
          combined += event.results[i][0].transcript + ' ';
        }
        const cleaned = combined.trim();
        transcriptRef.current = cleaned;
        setTranscript(cleaned);
      };

      // eslint-disable-next-line @typescript-eslint/no-explicit-any
      recognition.onerror = (event: any) => {
        stopAudioMeter();
        if (event.error === 'no-speech') {
          setUiState('idle');
          showToast(
            'warning',
            'Aawaz Sunai Nahi Di',
            'Kripya mic ke paas thoda tez bolein ya neeche command button dabayein.'
          );
          return;
        }
        if (event.error === 'aborted') {
          setUiState('idle');
          return;
        }
        setUiState('error');
        setErrorMessage(
          `Microphone error (${event.error}). Make sure microphone permission is allowed in browser settings.`
        );
      };

      recognition.onend = () => {
        stopAudioMeter();
        if (silenceTimerRef.current) clearTimeout(silenceTimerRef.current);
        const captured = transcriptRef.current.trim();
        if (captured) {
          void handleDirectSpeakAndExecute(captured);
        } else {
          setUiState((prev) => (prev === 'listening' ? 'idle' : prev));
        }
      };

      recognitionRef.current = recognition;
      setUiState('listening');
      recognition.start();
    } catch (err) {
      stopAudioMeter();
      setUiState('error');
      setErrorMessage(extractErrorMessage(err));
    }
  }, [langHint, showToast, stopAudioMeter, handleDirectSpeakAndExecute]);

  const stopListening = useCallback(() => {
    stopAudioMeter();
    if (silenceTimerRef.current) clearTimeout(silenceTimerRef.current);
    if (recognitionRef.current) {
      try {
        recognitionRef.current.stop();
      } catch {
        // ignore
      }
    }
  }, [stopAudioMeter]);

  // If opened from bottom-center "Push-to-Talk Voice Hisaab", automatically start listening!
  useEffect(() => {
    if (autoStartMic) {
      const t = setTimeout(() => {
        startListening();
      }, 250);
      return () => clearTimeout(t);
    }
  }, [autoStartMic, startListening]);

  const handleRealUndoTransaction = async (txId: string) => {
    setReversingTxId(txId);
    try {
      await transactionsApi.reverse(txId, 'Undo from Voice Assistant Live Card');
      setUndoneIds((prev) => [...prev, txId]);
      const undoMsg =
        'Entry undo kar di gayi hai. Customer balance aur stock wapas pehle jaisa ho gaya hai.';
      void speakFeedback(undoMsg, true);
      showToast('success', 'Real Undo Complete!', undoMsg);
      refreshAllShopQueries();
    } catch (err) {
      showToast('error', 'Undo Failed', extractErrorMessage(err));
    } finally {
      setReversingTxId(null);
    }
  };

  const handleParseTranscript = async (textToParse?: string) => {
    const cleanText = (textToParse ?? transcript).trim();
    if (!cleanText) {
      showToast('warning', 'Empty Command', 'Please speak or enter a command first.');
      return;
    }

    if (directExecuteMode && typeof voiceApi.directExecute === 'function') {
      await handleDirectSpeakAndExecute(cleanText);
      return;
    }

    setTranscript(cleanText);
    transcriptRef.current = cleanText;
    setErrorMessage(null);
    setExecResult(null);
    setUndoneIds([]);
    setUiState('processing');

    try {
      const res = await voiceApi.parse(cleanText, langHint);
      setParseResult(res);
      setEditableActions(res.actions);
      setIdempotencyKey(`vexec-${res.voice_command_id}-${Date.now()}`);

      const queryAct = res.actions.find((a) => a.query_answer);
      if (queryAct?.query_answer) {
        void speakFeedback(queryAct.query_answer, false);
      }

      setUiState('recognized');
      setTimeout(() => {
        if (res.status === 'needs_clarification') {
          setUiState('needs_clarification');
        } else {
          setUiState('awaiting_confirmation');
        }
      }, 200);
    } catch (err) {
      setUiState('error');
      setErrorMessage(extractErrorMessage(err));
    }
  };

  const handleUpdateActionField = (index: number, patch: Partial<ParsedVoiceAction>) => {
    setEditableActions((prev) => {
      const copy = [...prev];
      const updated = { ...copy[index], ...patch };

      const errors: string[] = [];
      if (updated.intent === 'credit_sale' || updated.intent === 'repayment') {
        if (!updated.customer_id && !updated.customer_name) {
          errors.push('Customer is required.');
        }
        if (!updated.amount || updated.amount <= 0) {
          errors.push('Valid positive amount is required.');
        }
      } else if (updated.intent === 'cash_sale' || updated.intent === 'expense') {
        if (!updated.amount || updated.amount <= 0) {
          errors.push('Valid positive amount is required.');
        }
      } else if (updated.intent === 'low_stock_alert' || updated.intent === 'stock_update') {
        if (!updated.product_id && !updated.product_name) {
          errors.push('Product is required.');
        }
      }
      updated.validation_errors = errors;
      updated.needs_clarification = errors.length > 0;
      copy[index] = updated;

      const stillNeedsClarification = copy.some((a) => a.needs_clarification);
      setUiState(stillNeedsClarification ? 'needs_clarification' : 'awaiting_confirmation');
      return copy;
    });
  };

  const handleRemoveAction = (index: number) => {
    setEditableActions((prev) => {
      const next = prev.filter((_, i) => i !== index);
      if (next.length === 0) {
        setUiState('idle');
      } else {
        setUiState(
          next.some((a) => a.needs_clarification) ? 'needs_clarification' : 'awaiting_confirmation'
        );
      }
      return next;
    });
  };

  const handleExecuteConfirmed = async () => {
    if (editableActions.length === 0) return;
    if (editableActions.some((a) => a.needs_clarification)) {
      setUiState('needs_clarification');
      showToast('warning', 'Clarification Needed', 'Please fill in the highlighted uncertain field.');
      return;
    }

    setUiState('executing');
    setErrorMessage(null);
    setUndoneIds([]);
    try {
      const res = await voiceApi.execute({
        voice_command_id: parseResult?.voice_command_id,
        idempotency_key: idempotencyKey || `vexec-${Date.now()}`,
        actions: editableActions,
      });
      setExecResult(res);
      setUiState('success');

      const spokenText =
        res.results.map((r) => r.query_answer || r.title).join('. ') ||
        'Hisaab aur Excel file update ho gaya hai.';
      void speakFeedback(spokenText, false);
      showToast('success', 'Hisaab & Excel Updated!', res.summary_message);
      refreshAllShopQueries();
    } catch (err) {
      setUiState('error');
      const msg = extractErrorMessage(err);
      setErrorMessage(msg);
      showToast('error', 'Execution Failed', msg);
    }
  };

  const handleReset = () => {
    stopListening();
    setUiState('idle');
    setTranscript('');
    transcriptRef.current = '';
    setParseResult(null);
    setEditableActions([]);
    setEditingActionId(null);
    setExecResult(null);
    setErrorMessage(null);
    setSpokenResponseText('');
    setUndoneIds([]);
  };

  const meta = STATE_METADATA[uiState];

  return (
    <div className="bg-white rounded-2xl border border-[#E5E7EB] shadow-sm overflow-hidden animate-fade-up">
      {/* Top Banner */}
      <div className="relative bg-gradient-to-r from-[#166534] via-[#15803D] to-[#14532D] px-6 py-4 text-white flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 overflow-hidden">
        <div className="flex items-center gap-3.5">
          <BrandLogo
            size="md"
            animated
            showRipple={uiState === 'listening' || isSpeaking}
          />
          <div>
            <div className="flex items-center gap-2">
              <Sparkles className="w-4 h-4 text-[#F59E0B] animate-pulse" />
              <span className="text-xs font-bold uppercase tracking-wider text-amber-200">
                Voice-First Capture • Hinglish + Hindi + English
              </span>
            </div>
            <h2 className="text-lg font-extrabold mt-0.5 tracking-tight">
              &ldquo;Bolkar hisaab, bina rukawat dukaan.&rdquo;
            </h2>
          </div>
        </div>

        {/* Controls: Active Push-to-Talk Trigger + Voice TTS Test/Toggle + Language */}
        <div className="flex flex-wrap items-center gap-2 self-start sm:self-center">
          <button
            type="button"
            onClick={uiState === 'listening' ? stopListening : startListening}
            className={`inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-xl text-xs font-extrabold border transition-all shadow-sm ${
              uiState === 'listening'
                ? 'bg-[#DC2626] text-white border-red-300 animate-pulse'
                : 'bg-emerald-400 hover:bg-emerald-300 text-[#17211B] border-emerald-200'
            }`}
          >
            {uiState === 'listening' ? (
              <>
                <MicOff className="w-3.5 h-3.5" />
                <span>Stop Talking</span>
              </>
            ) : (
              <>
                <Mic className="w-3.5 h-3.5" />
                <span>Push-to-Talk Now</span>
              </>
            )}
          </button>

          <button
            type="button"
            onClick={() => {
              const nextState = !ttsEnabled;
              setTtsEnabled(nextState);
              if (nextState) {
                void speakFeedback('Namaste! DukaanSathi AI crystal clear voice chalu hai.', true);
              }
            }}
            className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-bold border transition-all ${
              ttsEnabled
                ? 'bg-[#F59E0B] text-[#17211B] border-amber-300'
                : 'bg-white/10 text-white border-white/20'
            }`}
          >
            {ttsEnabled ? <Volume2 className="w-4 h-4" /> : <VolumeX className="w-4 h-4" />}
            <span>{ttsEnabled ? 'ElevenLabs / HD Voice ON' : 'Voice Muted'}</span>
          </button>

          <button
            type="button"
            onClick={() => setShowElevenLabsConfig(!showElevenLabsConfig)}
            className="px-2.5 py-1.5 rounded-xl text-xs font-bold bg-white/15 hover:bg-white/25 text-white border border-white/20"
            title="Configure ElevenLabs API Key & Voice ID"
          >
            ⚙️ ElevenLabs Key
          </button>

          <select
            value={langHint}
            onChange={(e) => setLangHint(e.target.value)}
            aria-label="Voice recognition language"
            className="bg-white/15 text-white text-xs font-semibold rounded-xl px-3 py-1.5 border border-white/20 focus:outline-none"
          >
            <option value="en-IN" className="text-[#17211B]">
              🇮🇳 Hinglish / Indian English (Fastest)
            </option>
            <option value="hi-IN" className="text-[#17211B]">
              🇮🇳 Hindi Devanagari (hi-IN)
            </option>
          </select>
        </div>
      </div>

      <div className="p-5 space-y-4">
        {/* Local Pending Queue Banner */}
        {pendingQueue.length > 0 && (
          <div className="bg-amber-50 border border-amber-300 rounded-xl px-4 py-2.5 flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2 text-xs text-[#17211B]">
              <CloudOff className="w-4 h-4 text-[#D97706]" />
              <span>
                <strong>Local Pending Queue ({pendingQueue.length}):</strong> Saved offline safely.
              </span>
            </div>
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={async () => {
                  const first = pendingQueue[0];
                  savePendingQueue(pendingQueue.slice(1));
                  await handleDirectSpeakAndExecute(first);
                }}
                className="px-3 py-1 rounded-lg bg-[#166534] text-white text-xs font-bold"
              >
                Retry & Sync Now
              </button>
              <button
                type="button"
                onClick={() => savePendingQueue([])}
                className="px-2.5 py-1 rounded-lg bg-white border border-gray-300 text-xs font-semibold"
              >
                Clear
              </button>
            </div>
          </div>
        )}

        {/* Visual Voice State Indicator Bar */}
        <div
          data-testid="voice-state-banner"
          className={`flex items-center justify-between gap-3 px-4 py-2.5 rounded-xl border ${meta.colorClass}`}
        >
          <div className="flex items-center gap-3">
            <span className={`w-2.5 h-2.5 rounded-full shrink-0 ${meta.dotClass}`} />
            <div>
              <span className="text-xs font-extrabold uppercase tracking-wider block">
                {meta.badge}
              </span>
              <p className="text-xs sm:text-sm font-medium">{meta.title}</p>
            </div>
          </div>
          {uiState !== 'idle' && (
            <button
              type="button"
              onClick={handleReset}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-white/80 hover:bg-white text-xs font-semibold text-[#17211B] border border-[#E5E7EB] shrink-0"
            >
              <RotateCcw className="w-3.5 h-3.5" />
              Reset
            </button>
          )}
        </div>

        {/* Optional ElevenLabs API Key Configuration Panel */}
        {showElevenLabsConfig && (
          <div className="bg-[#F8FAF7] border-2 border-[#166534] rounded-xl p-4 space-y-3">
            <div className="flex items-center justify-between">
              <div>
                <h4 className="text-xs font-extrabold uppercase tracking-wider text-[#166534]">
                  🎙️ ElevenLabs Multilingual v2 Voice Configuration
                </h4>
                <p className="text-xs text-[#667085]">
                  Enter your ElevenLabs API key (`xi-api-key`) for ElevenLabs voice synthesis. When left blank, DukaanSathi automatically uses Studio Neural Hindi HD (`hi-IN-SwaraNeural`).
                </p>
              </div>
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5">
              <input
                type="password"
                value={elevenLabsKeyInput}
                onChange={(e) => setElevenLabsKeyInput(e.target.value)}
                placeholder="Paste ElevenLabs API Key (sk_...)"
                className="sm:col-span-2 rounded-xl border border-[#E5E7EB] px-3 py-2 text-xs bg-white"
              />
              <select
                value={elevenLabsVoiceId}
                onChange={(e) => setElevenLabsVoiceId(e.target.value)}
                className="rounded-xl border border-[#E5E7EB] px-3 py-2 text-xs font-semibold bg-white"
              >
                <option value="21m00Tcm4TlvDq8ikWAM">Rachel (Multilingual v2)</option>
                <option value="pNInz6obpgDQGcFmaJgB">Adam (Multilingual v2)</option>
                <option value="EXAVITQu4vr4xnSDxMaL">Bella (Multilingual v2)</option>
                <option value="ErXwobaYiN019PkySvjV">Antoni (Multilingual v2)</option>
              </select>
            </div>
            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={async () => {
                  localStorage.setItem('dukaansathi_elevenlabs_key', elevenLabsKeyInput.trim());
                  localStorage.setItem('dukaansathi_elevenlabs_voice', elevenLabsVoiceId);
                  if (typeof voiceApi.saveElevenLabsConfig === 'function') {
                    await voiceApi.saveElevenLabsConfig(
                      elevenLabsKeyInput.trim(),
                      elevenLabsVoiceId
                    );
                  }
                  setShowElevenLabsConfig(false);
                  showToast(
                    'success',
                    'Voice Settings Saved!',
                    elevenLabsKeyInput.trim()
                      ? 'ElevenLabs Multilingual v2 API key activated.'
                      : 'Using Studio Neural Hindi HD Voice.'
                  );
                  void speakFeedback(
                    'Namaste! DukaanSathi AI voice test safal raha.',
                    true
                  );
                }}
                className="px-4 py-1.5 rounded-xl bg-[#166534] text-white text-xs font-bold"
              >
                Save & Test Voice
              </button>
            </div>
          </div>
        )}

        {/* Spoken Voice Audio Output (Text-to-Speech Banner) */}
        {spokenResponseText && (
          <div className="bg-[#FEF3C7]/80 border border-[#F59E0B] rounded-xl px-4 py-3 flex items-center justify-between gap-3">
            <div className="flex items-center gap-2.5">
              <Volume2
                className={`w-5 h-5 text-[#D97706] shrink-0 ${isSpeaking ? 'animate-bounce' : ''}`}
              />
              <div>
                <span className="text-[11px] font-extrabold uppercase tracking-wider text-[#D97706] block">
                  🔊 {ttsEngineLabel}
                </span>
                <p className="text-sm font-bold text-[#17211B]">{spokenResponseText}</p>
              </div>
            </div>
            <button
              type="button"
              onClick={() => void speakFeedback(spokenResponseText, true)}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-[#166534] hover:bg-[#14532D] text-white text-xs font-bold shrink-0"
            >
              <Volume2 className="w-3.5 h-3.5" />
              Phir Se Suno
            </button>
          </div>
        )}

        {/* Live Parsed Action Card (Appears right above Mic when Executed) */}
        {uiState === 'success' && execResult && (
          <div
            data-testid="voice-success-summary"
            className="bg-[#DCFCE7]/60 border-2 border-[#15803D] rounded-2xl p-4 space-y-3"
          >
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2.5">
                <CheckCircle2 className="w-5 h-5 text-[#15803D]" />
                <div>
                  <h3 className="text-sm font-extrabold text-[#17211B]">
                    Live Parsed Action Card — Executed ({execResult.results.length} Operation
                    {execResult.results.length > 1 ? 's' : ''})
                  </h3>
                  <p className="text-xs text-[#166534]">
                    Spoken: &ldquo;{transcript}&rdquo; • Synced to Ledger & Excel
                  </p>
                </div>
              </div>
              <button
                type="button"
                onClick={handleReset}
                className="px-3 py-1.5 rounded-xl bg-[#166534] text-white text-xs font-semibold"
              >
                New Command
              </button>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5">
              {execResult.results.map((r) => {
                const isReversibleTx =
                  r.reference_id &&
                  (r.intent === 'credit_sale' ||
                    r.intent === 'repayment' ||
                    r.intent === 'cash_sale');
                const isAlreadyUndone = r.reference_id && undoneIds.includes(r.reference_id);

                return (
                  <div
                    key={r.action_id}
                    className={`bg-white rounded-xl p-3.5 border shadow-sm flex flex-col justify-between gap-2 ${
                      isAlreadyUndone ? 'opacity-50 border-red-300' : 'border-green-200'
                    }`}
                  >
                    <div>
                      <span className="text-[10px] font-extrabold uppercase tracking-wider px-2 py-0.5 rounded bg-[#DCFCE7] text-[#166534]">
                        {r.intent.replace('_', ' ')}
                      </span>
                      <h4
                        className={`text-xs font-bold text-[#17211B] mt-1.5 ${
                          isAlreadyUndone ? 'line-through' : ''
                        }`}
                      >
                        {r.title}
                      </h4>
                      <p className="text-xs text-[#667085] mt-0.5">{r.detail}</p>
                    </div>

                    {isReversibleTx && (
                      <div className="pt-2 border-t border-gray-100 flex justify-end">
                        {isAlreadyUndone ? (
                          <span className="text-[11px] font-bold text-[#DC2626]">
                            ✓ Reversed (Undone)
                          </span>
                        ) : (
                          <button
                            type="button"
                            onClick={() => void handleRealUndoTransaction(r.reference_id!)}
                            disabled={reversingTxId === r.reference_id}
                            className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-red-50 hover:bg-red-100 text-[#DC2626] border border-red-200 text-[11px] font-bold"
                          >
                            <Undo2 className="w-3 h-3" />
                            {reversingTxId === r.reference_id ? 'Reversing...' : 'Real Undo'}
                          </button>
                        )}
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          </div>
        )}

        {/* Prominent Microphone + Live Audio Volume Meter + Editable Transcript Input */}
        <div className="flex flex-col md:flex-row items-center gap-4 bg-[#F8FAF7] p-4 rounded-2xl border border-[#E5E7EB]">
          <div className="flex flex-col items-center">
            <div className="relative flex items-center justify-center">
              {(uiState === 'listening' || isSpeaking) && (
                <>
                  <span className="absolute inset-0 rounded-full bg-[#DC2626]/30 animate-sonic-ripple pointer-events-none" />
                  <span className="absolute inset-0 rounded-full bg-[#F59E0B]/25 animate-sonic-ripple-delayed pointer-events-none" />
                </>
              )}
              <button
                type="button"
                data-testid="voice-mic-button"
                onClick={uiState === 'listening' ? stopListening : startListening}
                disabled={uiState === 'processing' || uiState === 'executing'}
                className={`relative z-10 w-20 h-20 rounded-full flex items-center justify-center shadow-lg transition-all duration-300 focus:outline-none focus:ring-4 ${
                  uiState === 'listening'
                    ? 'bg-[#DC2626] hover:bg-red-700 text-white focus:ring-red-200 scale-105'
                    : 'bg-[#166534] hover:bg-[#14532D] hover:scale-105 text-white focus:ring-green-200'
                } disabled:opacity-50`}
                aria-label={uiState === 'listening' ? 'Stop listening' : 'Start speaking'}
              >
                {uiState === 'listening' ? (
                  <MicOff className="w-8 h-8 animate-pulse" />
                ) : (
                  <Mic className="w-8 h-8" />
                )}
              </button>
            </div>
            <span className="text-xs font-bold text-[#166534] mt-1.5">
              {uiState === 'listening'
                ? `Listening... (Vol: ${micLevel}%)`
                : 'Mic Dabayein & Bolein'}
            </span>

            {uiState === 'listening' && (
              <div
                data-testid="voice-waveform"
                className="flex items-center justify-center gap-1 h-5 mt-1"
              >
                {[0, 150, 300, 100, 250, 50, 200].map((delay, i) => (
                  <span
                    key={i}
                    style={{ animationDelay: `${delay}ms` }}
                    className="w-1 h-4 bg-[#DC2626] rounded-full animate-voice-wave"
                  />
                ))}
              </div>
            )}
          </div>

          <div className="flex-1 w-full space-y-2">
            <div className="flex flex-col sm:flex-row gap-2">
              <textarea
                id="voice-transcript-input"
                data-testid="voice-transcript-input"
                rows={2}
                value={transcript}
                onChange={(e) => {
                  setTranscript(e.target.value);
                  transcriptRef.current = e.target.value;
                }}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' && !e.shiftKey) {
                    e.preventDefault();
                    void handleDirectSpeakAndExecute();
                  }
                }}
                placeholder='Bolein ya yahan likhkar Enter dabayein: "Ramesh ke khaate mein 250 rupaye chini aur dal ke likh do, Aman ne aaj 100 rupaye udhaar wapas diye, aur pyaj ka stock kam hai."'
                className="flex-1 rounded-xl border border-[#E5E7EB] bg-white px-4 py-2.5 text-sm text-[#17211B] placeholder:text-gray-400 focus:border-[#166534] focus:outline-none"
              />
              <div className="flex sm:flex-col gap-2 shrink-0">
                <button
                  type="button"
                  onClick={() => void handleDirectSpeakAndExecute()}
                  disabled={!transcript.trim() || uiState === 'processing' || uiState === 'executing'}
                  className="inline-flex items-center justify-center gap-1.5 px-4 py-2.5 rounded-xl bg-[#166534] hover:bg-[#14532D] text-white text-xs font-extrabold shadow-sm transition-colors disabled:opacity-50"
                >
                  <Zap className="w-4 h-4 text-[#F59E0B]" />
                  Direct Save & Speak
                </button>
                <button
                  type="button"
                  data-testid="voice-parse-button"
                  onClick={() => void handleParseTranscript()}
                  disabled={!transcript.trim() || uiState === 'processing' || uiState === 'executing'}
                  className="inline-flex items-center justify-center gap-1.5 px-4 py-2 rounded-xl bg-white border border-[#166534] text-[#166534] hover:bg-green-50 text-xs font-bold transition-colors disabled:opacity-50"
                >
                  <Send className="w-3.5 h-3.5" />
                  Extract Actions
                </button>
              </div>
            </div>
          </div>
        </div>

        {/* Store-Aligned Sample Command Chips */}
        <div>
          <p className="text-xs font-bold uppercase tracking-wider text-[#667085] mb-2">
            One-Tap Rush-Hour Command Chips ({activeShop?.category || 'Kirana Store'}):
          </p>
          <div className="flex flex-wrap gap-2">
            {(compact ? currentPresets.slice(0, 5) : currentPresets).map((preset, idx) => (
              <button
                key={idx}
                type="button"
                onClick={() => void handleDirectSpeakAndExecute(preset.command)}
                className={`text-left px-3 py-1.5 rounded-xl text-xs font-bold border transition-all ${
                  idx === 0
                    ? 'bg-[#FEF3C7] text-[#17211B] border-[#F59E0B] hover:bg-amber-200/70'
                    : 'bg-[#F8FAF7] text-[#17211B] border-[#E5E7EB] hover:border-[#166534]'
                }`}
              >
                {preset.label}
              </button>
            ))}
          </div>
        </div>

        {/* Error State Banner */}
        {uiState === 'error' && errorMessage && (
          <div
            data-testid="voice-error-box"
            className="bg-red-50 border border-red-200 rounded-2xl p-4 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4"
          >
            <div className="flex items-start gap-3">
              <XCircle className="w-5 h-5 text-[#DC2626] shrink-0 mt-0.5" />
              <div>
                <h4 className="text-sm font-bold text-[#DC2626]">Action Stopped</h4>
                <p className="text-xs text-[#17211B] mt-0.5">{errorMessage}</p>
              </div>
            </div>
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => void handleParseTranscript()}
                className="px-3.5 py-2 rounded-xl bg-[#166534] text-white text-xs font-semibold hover:bg-[#14532D]"
              >
                Retry
              </button>
              <button
                type="button"
                onClick={handleReset}
                className="px-3.5 py-2 rounded-xl bg-white border border-[#E5E7EB] text-xs font-semibold text-[#17211B]"
              >
                Cancel
              </button>
            </div>
          </div>
        )}

        {/* Smart Confirmation & Uncertain-Field Highlighting Card */}
        {(uiState === 'recognized' ||
          uiState === 'needs_clarification' ||
          uiState === 'awaiting_confirmation' ||
          uiState === 'executing') &&
          editableActions.length > 0 && (
            <div data-testid="voice-preview-panel" className="space-y-4 pt-2 border-t border-[#E5E7EB]">
              <div className="flex items-center justify-between">
                <h3 className="text-sm font-bold text-[#17211B]">
                  Live Parsed Action Card ({editableActions.length} Action
                  {editableActions.length > 1 ? 's' : ''})
                </h3>
              </div>

              <div className="grid grid-cols-1 gap-3">
                {editableActions.map((act, index) => {
                  const intentMeta = INTENT_LABELS[act.intent] || {
                    label: act.intent,
                    badgeClass: 'bg-gray-100 text-gray-800',
                  };
                  const isEditing = editingActionId === act.action_id || act.needs_clarification;

                  return (
                    <div
                      key={act.action_id}
                      data-testid={`voice-action-card-${index}`}
                      className={`rounded-2xl border p-4 ${
                        act.needs_clarification
                          ? 'border-2 border-[#D97706] bg-amber-50/50'
                          : 'border-[#E5E7EB] bg-white'
                      }`}
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
                        <div className="flex items-center gap-2">
                          <span className="w-6 h-6 rounded-full bg-[#166534] text-white text-xs font-bold flex items-center justify-center">
                            {index + 1}
                          </span>
                          <span className={`px-2.5 py-1 rounded-full text-xs font-bold ${intentMeta.badgeClass}`}>
                            {intentMeta.label}
                          </span>
                        </div>

                        <div className="flex items-center gap-1.5">
                          <button
                            type="button"
                            onClick={() => setEditingActionId(isEditing ? null : act.action_id)}
                            className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg border border-[#E5E7EB] bg-white text-xs font-semibold text-[#17211B]"
                          >
                            <Edit3 className="w-3.5 h-3.5" />
                            {isEditing ? 'Done' : 'Edit'}
                          </button>
                          <button
                            type="button"
                            onClick={() => handleRemoveAction(index)}
                            className="p-1.5 rounded-lg text-[#667085] hover:text-[#DC2626]"
                            aria-label="Remove action"
                          >
                            <Trash2 className="w-4 h-4" />
                          </button>
                        </div>
                      </div>

                      {act.needs_clarification && (
                        <div className="mb-3 p-3 rounded-xl bg-[#FEF3C7] border border-amber-300 flex items-start gap-2.5">
                          <AlertTriangle className="w-4 h-4 text-[#D97706] shrink-0 mt-0.5" />
                          <div className="text-xs text-[#17211B] font-bold">
                            {act.clarification_question || 'Please complete highlighted field below:'}
                          </div>
                        </div>
                      )}

                      {!isEditing ? (
                        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 text-sm">
                          {act.customer_name && (
                            <div className="flex items-center gap-2">
                              <UserCheck className="w-4 h-4 text-[#166534]" />
                              <span className="font-bold text-[#17211B]">{act.customer_name}</span>
                            </div>
                          )}

                          {act.amount !== null && act.amount !== undefined && (
                            <div className="flex items-center gap-2">
                              <IndianRupee className="w-4 h-4 text-[#166534]" />
                              <span className="font-extrabold text-[#17211B]">
                                {formatINR(act.amount)}
                              </span>
                            </div>
                          )}

                          {(act.product_name || act.items.length > 0) && (
                            <div className="flex items-center gap-2">
                              <Package className="w-4 h-4 text-[#166534]" />
                              <span className="font-semibold text-[#17211B]">
                                {act.product_name || act.items.map((it) => it.name).join(', ')}
                              </span>
                            </div>
                          )}

                          {act.query_answer && (
                            <div className="sm:col-span-3 p-3 rounded-xl bg-[#F8FAF7] border border-[#E5E7EB] flex items-center justify-between gap-3">
                              <p className="text-sm font-semibold text-[#17211B]">{act.query_answer}</p>
                              <button
                                type="button"
                                onClick={() => void speakFeedback(act.query_answer || '', true)}
                                className="px-2.5 py-1 rounded-lg bg-white border border-[#E5E7EB] text-xs font-semibold text-[#166534]"
                              >
                                🔊 Listen
                              </button>
                            </div>
                          )}

                          {act.draft_message && (
                            <div className="sm:col-span-3 p-3 rounded-xl bg-teal-50 border border-teal-200 flex items-center justify-between gap-3">
                              <p className="text-xs font-medium text-teal-950">{act.draft_message}</p>
                              <button
                                type="button"
                                onClick={() => {
                                  void navigator.clipboard.writeText(act.draft_message || '');
                                  showToast('success', 'Copied', 'Reminder message copied.');
                                }}
                                className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-white border border-teal-300 text-xs font-semibold text-teal-900 shrink-0"
                              >
                                <Copy className="w-3.5 h-3.5" />
                                Copy
                              </button>
                            </div>
                          )}
                        </div>
                      ) : (
                        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 pt-2 border-t border-[#E5E7EB]">
                          {(act.intent === 'credit_sale' || act.intent === 'repayment') && (
                            <div>
                              <label className="block text-xs font-semibold text-[#667085] mb-1">
                                Select Customer
                              </label>
                              <select
                                value={act.customer_id || ''}
                                onChange={(e) => {
                                  const selected = customers.find((c) => c.id === e.target.value);
                                  handleUpdateActionField(index, {
                                    customer_id: selected ? selected.id : null,
                                    customer_name: selected ? selected.name : act.customer_name,
                                  });
                                }}
                                className={`w-full rounded-xl border px-3 py-2 text-xs font-semibold bg-white ${
                                  !act.customer_id && !act.customer_name
                                    ? 'border-2 border-[#D97706]'
                                    : 'border-[#E5E7EB]'
                                }`}
                              >
                                <option value="">-- Choose Customer --</option>
                                {customers.map((c) => (
                                  <option key={c.id} value={c.id}>
                                    {c.name} (₹{c.current_balance})
                                  </option>
                                ))}
                              </select>
                            </div>
                          )}

                          {(act.intent === 'credit_sale' ||
                            act.intent === 'repayment' ||
                            act.intent === 'cash_sale' ||
                            act.intent === 'expense') && (
                            <div>
                              <label className="block text-xs font-semibold text-[#667085] mb-1">
                                Amount (₹)
                              </label>
                              <input
                                type="number"
                                min="1"
                                value={act.amount ?? ''}
                                onChange={(e) =>
                                  handleUpdateActionField(index, {
                                    amount: e.target.value ? Number(e.target.value) : null,
                                  })
                                }
                                className={`w-full rounded-xl border px-3 py-2 text-xs font-semibold bg-white ${
                                  !act.amount || act.amount <= 0
                                    ? 'border-2 border-[#D97706]'
                                    : 'border-[#E5E7EB]'
                                }`}
                              />
                            </div>
                          )}

                          {(act.intent === 'low_stock_alert' || act.intent === 'stock_update') && (
                            <div>
                              <label className="block text-xs font-semibold text-[#667085] mb-1">
                                Select Product
                              </label>
                              <select
                                value={act.product_id || ''}
                                onChange={(e) => {
                                  const prod = products.find((p) => p.id === e.target.value);
                                  handleUpdateActionField(index, {
                                    product_id: prod ? prod.id : null,
                                    product_name: prod ? prod.name : act.product_name,
                                  });
                                }}
                                className="w-full rounded-xl border border-[#E5E7EB] px-3 py-2 text-xs font-semibold bg-white"
                              >
                                <option value="">-- Select Product --</option>
                                {products.map((p) => (
                                  <option key={p.id} value={p.id}>
                                    {p.name}
                                  </option>
                                ))}
                              </select>
                            </div>
                          )}
                        </div>
                      )}
                    </div>
                  );
                })}
              </div>

              <div className="flex flex-wrap items-center justify-end gap-3 pt-2">
                <button
                  type="button"
                  onClick={handleReset}
                  className="px-4 py-2 rounded-xl border border-[#E5E7EB] text-xs font-semibold"
                >
                  Cancel
                </button>
                <button
                  type="button"
                  data-testid="voice-confirm-execute-button"
                  onClick={() => void handleExecuteConfirmed()}
                  disabled={
                    uiState === 'executing' ||
                    editableActions.some((a) => a.needs_clarification)
                  }
                  className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-[#166534] hover:bg-[#14532D] text-white text-xs font-bold shadow-sm disabled:opacity-50"
                >
                  <CheckCircle2 className="w-4 h-4" />
                  <span>Confirm & Execute ({editableActions.length})</span>
                  <ArrowRight className="w-4 h-4" />
                </button>
              </div>
            </div>
          )}
      </div>
    </div>
  );
};
