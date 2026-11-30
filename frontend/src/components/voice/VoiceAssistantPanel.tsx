import React, { useState, useEffect, useRef, useCallback, useMemo } from 'react';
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
  Phone,
  MessageCircle,
  X,
} from 'lucide-react';
import { useQueryClient, useQuery } from '@tanstack/react-query';
import {
  voiceApi,
  customersApi,
  inventoryApi,
  transactionsApi,
  reportsApi,
  extractErrorMessage,
  handleWhatsAppReceiptOutcome,
} from '../../services/api';
import type {
  VoiceUIState,
  ParsedVoiceAction,
  VoiceParseResponse,
  VoiceExecuteResponse,
  VoiceIntent,
  VoiceConversationState,
} from '../../types';
import { useAuth } from '../../context/AuthContext';
import { useToast } from '../../context/ToastContext';
import { formatINR, BrandLogo } from '../ui/CommonUI';
import {
  extractLivePhoneDigits,
  formatExactNumber,
  isValidIndianMobile,
} from '../../utils/numberParser';
import {
  getQuickActionChips,
  getDynamicInputPlaceholder,
} from '../../utils/shopVoiceSuggestions';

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
    title: 'Aaram se bolein — brief pauses pe cutoff nahi hoga; bolna khatam hote hi process hoga!',
    colorClass: 'bg-red-50 text-[#DC2626] border-red-200',
    dotClass: 'bg-[#DC2626] animate-ping',
  },
  processing: {
    badge: '3 • AI Processing',
    title: 'Understanding intent, exact numbers, items & shop context...',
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
    badge: '5 • Follow-Up Needed',
    title: 'Please answer the prompt below by voice or text to complete',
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
    title: 'Ledger, Stock & Excel File Updated!',
    colorClass: 'bg-[#DCFCE7] text-[#15803D] border-green-300',
    dotClass: 'bg-[#15803D]',
  },
  error: {
    badge: '9 • Error / Saved to Pending Queue',
    title: 'Could not complete immediately. Please retry below.',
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
  bulk_stock_add: { label: 'Bulk Stock Addition', badgeClass: 'bg-blue-100 text-blue-700' },
  update_stock_rates: { label: 'Item Rates Updated', badgeClass: 'bg-emerald-100 text-[#166534]' },
  create_customer: { label: 'Create Customer Khata', badgeClass: 'bg-indigo-100 text-indigo-700' },
  update_customer_phone: { label: 'Customer Mobile Saved', badgeClass: 'bg-teal-100 text-teal-800' },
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
  const { showToast, showTopAlert, dismissTopAlert } = useToast();

  const queueStorageKey = `dukaansathi_pending_voice_queue_${activeShop?.id || 'default'}`;

  const [uiState, setUiState] = useState<VoiceUIState>('idle');
  const [transcript, setTranscript] = useState<string>('');
  const [langHint, setLangHint] = useState<string>('en-IN');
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
  const [pendingQueue, setPendingQueue] = useState<string[]>([]);

  const [parseResult, setParseResult] = useState<VoiceParseResponse | null>(null);
  const [editableActions, setEditableActions] = useState<ParsedVoiceAction[]>([]);
  const [editingActionId, setEditingActionId] = useState<string | null>(null);
  const [execResult, setExecResult] = useState<VoiceExecuteResponse | null>(null);
  const [conversationState, setConversationState] = useState<VoiceConversationState | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [idempotencyKey, setIdempotencyKey] = useState<string>('');

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const recognitionRef = useRef<any>(null);
  const transcriptRef = useRef<string>('');
  const inputRef = useRef<HTMLTextAreaElement | null>(null);
  const silenceTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const hasSubmittedCurrentSessionRef = useRef<boolean>(false);
  const wasVoiceTriggeredRef = useRef<boolean>(false);
  const conversationStateRef = useRef<VoiceConversationState | null>(null);
  const voicesRef = useRef<SpeechSynthesisVoice[]>([]);
  const mediaStreamRef = useRef<MediaStream | null>(null);
  const audioContextRef = useRef<AudioContext | null>(null);
  const animFrameRef = useRef<number | null>(null);
  const audioPlayerRef = useRef<HTMLAudioElement | null>(null);
  const startListeningRef = useRef<(() => void) | null>(null);

  useEffect(() => {
    conversationStateRef.current = conversationState;
  }, [conversationState]);

  // Load shop-scoped pending queue whenever activeShop changes
  useEffect(() => {
    try {
      setPendingQueue(JSON.parse(localStorage.getItem(queueStorageKey) || '[]'));
    } catch {
      setPendingQueue([]);
    }
    setConversationState(null);
  }, [queueStorageKey]);

  const { data: customers = [] } = useQuery({
    queryKey: ['customers', activeShop?.id],
    queryFn: () => customersApi.list(),
  });

  const { data: products = [] } = useQuery({
    queryKey: ['products', activeShop?.id],
    queryFn: () => inventoryApi.list(),
  });

  const dynamicChips = useMemo(
    () => getQuickActionChips({ shop: activeShop, customers, products }),
    [activeShop, customers, products]
  );

  const dynamicPlaceholder = useMemo(
    () => getDynamicInputPlaceholder(activeShop),
    [activeShop]
  );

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
      localStorage.setItem(queueStorageKey, JSON.stringify(nextQueue));
    } catch {
      // ignore
    }
  };

  // Speak via ElevenLabs / Neural HD MP3 Audio Player and optionally invoke callback when finished
  const speakFeedback = useCallback(
    async (text: string, force = false, onFinished?: () => void) => {
      if (!text) {
        onFinished?.();
        return;
      }
      setSpokenResponseText(text);
      if (!ttsEnabled && !force) {
        onFinished?.();
        return;
      }

      const cleanForSpeech = text.replace(/₹/g, ' rupaye ');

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
            onFinished?.();
          };
          audio.onerror = () => {
            setIsSpeaking(false);
            URL.revokeObjectURL(audioUrl);
            onFinished?.();
          };
          await audio.play();
          return;
        } catch {
          setIsSpeaking(false);
        }
      }
      onFinished?.();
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
    async (textToRun?: string, triggeredByMic = false) => {
      const cleanText = (textToRun ?? transcriptRef.current ?? transcript).trim();
      if (!cleanText) {
        showToast('warning', 'Kuch Boliye', 'Mic dabayein ya command likhein.');
        return;
      }
      wasVoiceTriggeredRef.current = triggeredByMic;
      setTranscript(cleanText);
      transcriptRef.current = cleanText;
      setErrorMessage(null);
      setUndoneIds([]);
      setUiState('executing');

      try {
        const res = await voiceApi.directExecute(cleanText, langHint);
        if (res.parsed) {
          setParseResult(res.parsed);
          setEditableActions(res.parsed.actions);
        }

        const nextConv = res.conversation_state || null;
        setConversationState(nextConv);

        // Process automatic WhatsApp receipt & missing-phone TOP alerts cleanly
        const receipts = res.whatsapp_receipts || res.executed?.whatsapp_receipts || [];
        for (const wa of receipts) {
          handleWhatsAppReceiptOutcome(
            wa,
            { showToast, showTopAlert, dismissTopAlert },
            { triggerBrowserPdfDownload: wa.status === 'triggered' }
          );
        }

        const autoReopenMic = () => {
          if (triggeredByMic && nextConv?.is_expecting_reply) {
            setTimeout(() => {
              startListeningRef.current?.();
            }, 350);
          }
        };

        if (res.status === 'needs_clarification' || !res.executed) {
          setUiState('needs_clarification');
          setTranscript('');
          transcriptRef.current = '';
          void speakFeedback(res.tts_message, false, autoReopenMic);
          refreshAllShopQueries();
          return;
        }

        setExecResult(res.executed);
        setUiState(nextConv?.is_expecting_reply ? 'needs_clarification' : 'success');
        if (nextConv?.is_expecting_reply) {
          setTranscript('');
          transcriptRef.current = '';
        }

        void speakFeedback(res.tts_message, false, autoReopenMic);
        showToast(
          'success',
          nextConv?.is_expecting_reply ? 'Saved — Follow-Up Active' : 'Hisaab & Excel Updated!',
          res.tts_message
        );
        refreshAllShopQueries();

        // Execute explicit PDF download only if not already handled by whatsapp_receipts above
        if (receipts.length === 0) {
          for (const r of res.executed.results) {
            if (r.client_action?.type === 'download_receipt_pdf') {
              const hasPhone = Boolean(String(r.client_action.customer_phone || '').trim());
              const alreadyClip = Boolean(r.client_action.clipboard_copied);
              void reportsApi
                .sendWhatsAppReceiptDocument({
                  customer_name: String(r.client_action.customer_name || 'Customer'),
                  customer_phone: String(r.client_action.customer_phone || ''),
                  receipt_type: 'Voice Generated Official Khata Receipt',
                  amount: Number(r.client_action.amount || 0),
                  total_credit: Number(r.client_action.total_credit || 0),
                  total_repaid: Number(r.client_action.total_repaid || 0),
                  current_balance: Number(r.client_action.current_balance || 0),
                  open_whatsapp: hasPhone && !alreadyClip,
                  copy_to_clipboard: hasPhone && !alreadyClip,
                  skipNativeShare: true,
                })
                .catch((dlErr) => {
                  showToast('error', 'PDF Receipt Download Failed', extractErrorMessage(dlErr));
                });
            }
          }
        }
      } catch (err) {
        setUiState('error');
        const msg = extractErrorMessage(err);
        setErrorMessage(msg);
        void speakFeedback(`Galti hui: ${msg}`, false);
      }
    },
    [transcript, langHint, speakFeedback, showToast, showTopAlert, dismissTopAlert, refreshAllShopQueries]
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

  const finalizeAndSubmitListening = useCallback(() => {
    if (hasSubmittedCurrentSessionRef.current) return;
    if (silenceTimerRef.current) {
      clearTimeout(silenceTimerRef.current);
      silenceTimerRef.current = null;
    }
    const captured = transcriptRef.current.trim();
    if (recognitionRef.current) {
      try {
        recognitionRef.current.stop();
      } catch {
        // ignore
      }
    }
    stopAudioMeter();
    if (captured) {
      hasSubmittedCurrentSessionRef.current = true;
      void handleDirectSpeakAndExecute(captured, true);
    } else {
      setUiState((prev) => (prev === 'listening' ? 'idle' : prev));
    }
  }, [stopAudioMeter, handleDirectSpeakAndExecute]);

  const startListening = useCallback(() => {
    setErrorMessage(null);
    if (!conversationStateRef.current?.is_expecting_reply) {
      setExecResult(null);
    }
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const SpeechRecognition = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
    if (!SpeechRecognition) {
      showToast(
        'info',
        'Browser Speech Recognition Unavailable',
        'Please use Google Chrome or Microsoft Edge for live voice recognition, or type your command below.'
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
      if (silenceTimerRef.current) {
        clearTimeout(silenceTimerRef.current);
        silenceTimerRef.current = null;
      }

      hasSubmittedCurrentSessionRef.current = false;
      void startAudioLevelMeter();

      const recognition = new SpeechRecognition();
      recognition.lang = langHint;
      recognition.interimResults = true;
      // Continuous listening prevents premature cutoffs during pauses, multi-item lists, or 10-digit phone dictation!
      recognition.continuous = true;
      recognition.maxAlternatives = 3;

      transcriptRef.current = '';
      setTranscript('');

      const activeListenMode = conversationStateRef.current?.listen_mode || 'normal';
      const prevPhoneDigits = String(
        conversationStateRef.current?.pending_context?.collected_digits || ''
      );

      // eslint-disable-next-line @typescript-eslint/no-explicit-any
      recognition.onresult = (event: any) => {
        let combined = '';
        for (let i = 0; i < event.results.length; i++) {
          const resList = event.results[i];
          // Pick the best alternative — prefer numeric clarity when capturing phone digits or numbers
          let bestTranscript = resList[0]?.transcript || '';
          if (resList.length > 1) {
            for (let a = 0; a < resList.length; a++) {
              const cand = String(resList[a]?.transcript || '');
              if (activeListenMode === 'phone_number') {
                if (extractLivePhoneDigits(cand).length > extractLivePhoneDigits(bestTranscript).length) {
                  bestTranscript = cand;
                }
              } else if (/\d/.test(cand) && !/\d/.test(bestTranscript)) {
                bestTranscript = cand;
              }
            }
          }
          combined += bestTranscript + ' ';
        }

        const cleaned = combined.trim();
        transcriptRef.current = cleaned;
        setTranscript(cleaned);

        // Reset adaptive silence timer on every spoken chunk
        if (silenceTimerRef.current) clearTimeout(silenceTimerRef.current);

        let waitMs = activeListenMode === 'phone_number' ? 4200 : activeListenMode === 'bulk_rates' ? 3200 : 2200;

        // If capturing a 10-digit mobile number and valid 10 digits [6-9] are captured, settle quickly!
        if (activeListenMode === 'phone_number') {
          const totalCapturedDigits = extractLivePhoneDigits(prevPhoneDigits + ' ' + cleaned);
          if (isValidIndianMobile(totalCapturedDigits)) {
            waitMs = 1100;
          }
        }

        silenceTimerRef.current = setTimeout(() => {
          finalizeAndSubmitListening();
        }, waitMs);
      };

      // eslint-disable-next-line @typescript-eslint/no-explicit-any
      recognition.onerror = (event: any) => {
        stopAudioMeter();
        if (silenceTimerRef.current) clearTimeout(silenceTimerRef.current);
        if (event.error === 'no-speech') {
          setUiState(conversationStateRef.current?.is_expecting_reply ? 'needs_clarification' : 'idle');
          showToast(
            'warning',
            'Aawaz Sunai Nahi Di',
            'Kripya mic ke paas saaf bolein ya neeche text box mein likhein.'
          );
          return;
        }
        if (event.error === 'aborted') {
          setUiState(conversationStateRef.current?.is_expecting_reply ? 'needs_clarification' : 'idle');
          return;
        }
        setUiState('error');
        setErrorMessage(
          `Microphone error (${event.error}). Make sure microphone permission is allowed in browser settings.`
        );
      };

      recognition.onend = () => {
        stopAudioMeter();
        if (silenceTimerRef.current) {
          clearTimeout(silenceTimerRef.current);
          silenceTimerRef.current = null;
        }
        if (hasSubmittedCurrentSessionRef.current) return;
        const captured = transcriptRef.current.trim();
        if (captured) {
          hasSubmittedCurrentSessionRef.current = true;
          void handleDirectSpeakAndExecute(captured, true);
        } else {
          setUiState((prev) =>
            prev === 'listening'
              ? conversationStateRef.current?.is_expecting_reply
                ? 'needs_clarification'
                : 'idle'
              : prev
          );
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
  }, [langHint, showToast, stopAudioMeter, finalizeAndSubmitListening, handleDirectSpeakAndExecute]);

  useEffect(() => {
    startListeningRef.current = startListening;
  }, [startListening]);

  const stopListening = useCallback(() => {
    finalizeAndSubmitListening();
  }, [finalizeAndSubmitListening]);

  useEffect(() => {
    if (autoStartMic) {
      const t = setTimeout(() => {
        startListening();
      }, 250);
      return () => clearTimeout(t);
    }
  }, [autoStartMic, startListening]);

  const handleCancelFollowUp = async () => {
    try {
      if (typeof voiceApi.resetSession === 'function') {
        await voiceApi.resetSession();
      }
    } catch {
      // ignore
    }
    setConversationState(null);
    setUiState('idle');
    setTranscript('');
    transcriptRef.current = '';
  };

  const handleRealUndoTransaction = async (refId: string, intent?: string) => {
    setReversingTxId(refId);
    try {
      if (intent === 'expense') {
        await transactionsApi.deleteExpense(refId);
      } else {
        await transactionsApi.reverse(refId, 'Instant Undo from Voice Assistant Card');
      }
      setUndoneIds((prev) => [...prev, refId]);
      const undoMsg =
        'Entry instant undo kar di gayi hai. Customer balance aur stock wapas pehle jaisa ho gaya hai.';
      void speakFeedback(undoMsg, true);
      showToast('success', 'Instant Undo Complete!', undoMsg);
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

      for (const wa of res.whatsapp_receipts || []) {
        handleWhatsAppReceiptOutcome(
          wa,
          { showToast, showTopAlert, dismissTopAlert },
          { triggerBrowserPdfDownload: wa.status === 'triggered' }
        );
      }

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
    if (recognitionRef.current) {
      try {
        recognitionRef.current.abort();
      } catch {
        // ignore
      }
    }
    stopAudioMeter();
    void handleCancelFollowUp();
    setParseResult(null);
    setEditableActions([]);
    setEditingActionId(null);
    setExecResult(null);
    setErrorMessage(null);
    setSpokenResponseText('');
    setUndoneIds([]);
  };

  const meta = STATE_METADATA[uiState];

  // Live phone-digit progress when in awaiting_customer_phone flow
  const livePhoneDigits =
    conversationState?.pending_flow === 'awaiting_customer_phone'
      ? extractLivePhoneDigits(
          `${conversationState.pending_context?.collected_digits || ''} ${transcript}`
        )
      : '';

  return (
    <div className="bg-white rounded-2xl border border-[#E5E7EB] shadow-sm overflow-hidden animate-fade-up">
      {/* Top Banner */}
      <div className="relative bg-gradient-to-r from-[#166534] via-[#15803D] to-[#14532D] px-6 py-4 text-white flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 overflow-hidden">
        <div className="flex items-center gap-3.5">
          <BrandLogo size="md" animated showRipple={uiState === 'listening' || isSpeaking} />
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

        {/* Controls */}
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
                <span>Done / Submit</span>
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
            <span>{ttsEnabled ? 'HD Voice ON' : 'Voice Muted'}</span>
          </button>

          <button
            type="button"
            onClick={() => setShowElevenLabsConfig(!showElevenLabsConfig)}
            className="px-2.5 py-1.5 rounded-xl text-xs font-bold bg-white/15 hover:bg-white/25 text-white border border-white/20"
            title="Configure ElevenLabs API Key & Voice ID"
          >
            ⚙️ Voice Key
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

        {/* Active Multi-Turn Conversational Follow-Up Banner */}
        {conversationState?.is_expecting_reply && (
          <div
            data-testid="voice-followup-card"
            className="bg-[#FEF3C7] border-2 border-[#D97706] rounded-2xl p-4 space-y-3"
          >
            <div className="flex items-start justify-between gap-3">
              <div className="flex items-start gap-2.5">
                {conversationState.pending_flow === 'awaiting_customer_phone' ? (
                  <Phone className="w-5 h-5 text-[#B45309] shrink-0 mt-0.5" />
                ) : (
                  <MessageCircle className="w-5 h-5 text-[#B45309] shrink-0 mt-0.5" />
                )}
                <div>
                  <span className="text-[11px] font-extrabold uppercase tracking-wider text-[#B45309] block">
                    {conversationState.pending_flow === 'awaiting_stock_rates'
                      ? 'Multi-Turn Flow • Waiting for Item Rates'
                      : conversationState.pending_flow === 'awaiting_customer_phone'
                      ? 'Multi-Turn Flow • Listening Patiently for 10-Digit Mobile Number'
                      : conversationState.pending_flow === 'awaiting_missing_customer'
                      ? 'Multi-Turn Flow • Waiting for Customer Name'
                      : 'Multi-Turn Flow • Waiting for Exact Amount'}
                  </span>
                  <p className="text-sm font-bold text-[#17211B] mt-0.5">
                    {conversationState.prompt_text || spokenResponseText}
                  </p>
                </div>
              </div>
              <button
                type="button"
                onClick={() => void handleCancelFollowUp()}
                className="p-1.5 rounded-lg bg-white/80 hover:bg-white text-[#667085]"
                aria-label="Cancel follow-up"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            {/* Pending Stock Items Badges */}
            {conversationState.pending_flow === 'awaiting_stock_rates' &&
              Array.isArray(conversationState.pending_context?.items) && (
                <div className="space-y-2">
                  <div className="flex flex-wrap gap-1.5">
                    {conversationState.pending_context.items.map(
                      (it: {
                        product_id: string;
                        name: string;
                        quantity: number;
                        unit: string;
                        purchase_price?: number;
                        selling_price?: number;
                        rate_saved?: boolean;
                      }) => (
                        <span
                          key={it.product_id}
                          className={`px-2.5 py-1 rounded-lg text-xs font-bold border ${
                            it.rate_saved
                              ? 'bg-[#DCFCE7] text-[#15803D] border-green-300'
                              : 'bg-white text-[#17211B] border-amber-300'
                          }`}
                        >
                          {it.rate_saved ? '✓ ' : ''}
                          {it.name} ({it.quantity} {it.unit})
                          {it.rate_saved && (it.purchase_price || it.selling_price)
                            ? ` • ${it.purchase_price ? `Buy ₹${it.purchase_price}` : ''}${
                                it.purchase_price && it.selling_price ? ' / ' : ''
                              }${it.selling_price ? `Sell ₹${it.selling_price}` : ''}`
                            : ''}
                        </span>
                      )
                    )}
                  </div>
                  <p className="text-[11px] font-medium text-[#92400E]">
                    Tip: Speak both purchase &amp; selling prices together — e.g.{' '}
                    <span className="font-bold">
                      &ldquo;aloo 20 mein kharida 30 mein bechna hai, bhindi 35 mein kharidi 50 mein bechni hai&rdquo;
                    </span>
                  </p>
                </div>
              )}

            {/* Live 10-Digit Mobile Progress Bar */}
            {conversationState.pending_flow === 'awaiting_customer_phone' && (
              <div className="flex flex-wrap items-center justify-between gap-2 bg-white/90 rounded-xl px-3.5 py-2 border border-amber-200">
                <div className="text-xs font-bold text-[#17211B]">
                  Captured Digits:{' '}
                  <span
                    className={`font-mono text-sm ${
                      livePhoneDigits.length >= 10 && !isValidIndianMobile(livePhoneDigits)
                        ? 'text-[#DC2626]'
                        : 'text-[#166534]'
                    }`}
                  >
                    {livePhoneDigits || '—'}
                  </span>{' '}
                  <span className="text-[#667085]">({Math.min(10, livePhoneDigits.length)}/10)</span>
                  {livePhoneDigits.length >= 10 && !isValidIndianMobile(livePhoneDigits) && (
                    <span className="ml-2 text-[11px] font-bold text-[#DC2626]">
                      (Must be 10 digits starting 6-9)
                    </span>
                  )}
                </div>
                <div className="flex items-center gap-2">
                  {livePhoneDigits.length > 0 && (
                    <button
                      type="button"
                      onClick={() => void handleDirectSpeakAndExecute('galat phir se', false)}
                      className="px-2.5 py-1 rounded-lg bg-white border border-gray-300 text-gray-700 text-xs font-bold hover:bg-gray-50"
                    >
                      Clear Digits
                    </button>
                  )}
                  <button
                    type="button"
                    onClick={() => startListening()}
                    className="inline-flex items-center gap-1 px-3 py-1 rounded-lg bg-[#166534] text-white text-xs font-bold"
                  >
                    <Mic className="w-3.5 h-3.5" />
                    Speak Number
                  </button>
                  <button
                    type="button"
                    data-testid="skip-customer-phone-button"
                    onClick={() =>
                      void handleDirectSpeakAndExecute(
                        conversationState.detected_language === 'english'
                          ? "I don't have the number"
                          : conversationState.detected_language === 'hindi'
                          ? 'मेरे पास नंबर नहीं है'
                          : 'mere paas number nahi hai',
                        false
                      )
                    }
                    className="px-3 py-1 rounded-lg bg-white border border-amber-400 text-[#B45309] text-xs font-bold hover:bg-amber-50"
                  >
                    No Number / Skip
                  </button>
                </div>
              </div>
            )}

            {conversationState.pending_flow === 'awaiting_stock_rates' && (
              <div className="flex justify-end gap-2">
                <button
                  type="button"
                  onClick={() => startListening()}
                  className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-[#166534] text-white text-xs font-bold"
                >
                  <Mic className="w-3.5 h-3.5" />
                  Speak Rates Now
                </button>
                <button
                  type="button"
                  onClick={() =>
                    void handleDirectSpeakAndExecute(
                      conversationState.detected_language === 'english' ? 'skip' : 'baad mein',
                      false
                    )
                  }
                  className="px-3 py-1.5 rounded-lg bg-white border border-amber-400 text-[#B45309] text-xs font-bold"
                >
                  Skip Rates for Now
                </button>
              </div>
            )}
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
          {(uiState !== 'idle' || conversationState?.is_expecting_reply) && (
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
            <div>
              <h4 className="text-xs font-extrabold uppercase tracking-wider text-[#166534]">
                🎙️ ElevenLabs Multilingual v2 Voice Configuration
              </h4>
              <p className="text-xs text-[#667085]">
                Enter your ElevenLabs API key for ElevenLabs voice synthesis. When left blank,
                DukaanSathi automatically uses Studio Neural Hindi HD (hi-IN-SwaraNeural).
              </p>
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
                  void speakFeedback('Namaste! DukaanSathi AI voice test safal raha.', true);
                }}
                className="px-4 py-1.5 rounded-xl bg-[#166534] text-white text-xs font-bold"
              >
                Save & Test Voice
              </button>
            </div>
          </div>
        )}

        {/* Spoken Voice Audio Output Banner */}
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

        {/* Live Parsed Action Card (Executed) */}
        {execResult && execResult.results.length > 0 && (uiState === 'success' || conversationState?.is_expecting_reply) && (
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
                  <p className="text-xs text-[#166534]">Synced to Ledger, Inventory &amp; Excel</p>
                </div>
              </div>
              <div className="flex items-center gap-2">
                {(() => {
                  const firstUndoable = execResult.results.find(
                    (resItem) =>
                      Boolean(resItem.reference_id) &&
                      !undoneIds.includes(resItem.reference_id!) &&
                      (resItem.intent === 'credit_sale' ||
                        resItem.intent === 'repayment' ||
                        resItem.intent === 'cash_sale' ||
                        resItem.intent === 'expense')
                  );
                  if (!firstUndoable?.reference_id) return null;
                  return (
                    <button
                      type="button"
                      data-testid="header-instant-undo-button"
                      onClick={() =>
                        void handleRealUndoTransaction(firstUndoable.reference_id!, firstUndoable.intent)
                      }
                      disabled={reversingTxId === firstUndoable.reference_id}
                      className="inline-flex items-center gap-1 px-3 py-1.5 rounded-xl bg-white hover:bg-red-50 text-[#DC2626] border border-red-300 text-xs font-extrabold shadow-sm"
                    >
                      <Undo2 className="w-3.5 h-3.5" />
                      {reversingTxId === firstUndoable.reference_id ? 'Reversing...' : 'Instant Undo'}
                    </button>
                  );
                })()}
                {!conversationState?.is_expecting_reply && (
                  <button
                    type="button"
                    onClick={handleReset}
                    className="px-3 py-1.5 rounded-xl bg-[#166534] text-white text-xs font-semibold"
                  >
                    New Command
                  </button>
                )}
              </div>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5">
              {execResult.results.map((r) => {
                const isReversible =
                  Boolean(r.reference_id) &&
                  (r.intent === 'credit_sale' ||
                    r.intent === 'repayment' ||
                    r.intent === 'cash_sale' ||
                    r.intent === 'expense');
                const isAlreadyUndone = Boolean(r.reference_id && undoneIds.includes(r.reference_id));
                const ca = (r.client_action || {}) as Record<string, unknown>;
                const matchedCust = customers.find(
                  (c) =>
                    (ca.customer_id && c.id === String(ca.customer_id)) ||
                    (ca.customer_name && c.name.toLowerCase() === String(ca.customer_name).toLowerCase())
                );
                const custName =
                  (ca.customer_name ? String(ca.customer_name) : '') ||
                  r.whatsapp_receipt?.customer_name ||
                  matchedCust?.name ||
                  '';
                const exactAmt =
                  typeof ca.amount === 'number'
                    ? ca.amount
                    : r.whatsapp_receipt?.amount;
                const itemsText = ca.items_summary ? String(ca.items_summary) : '';
                const phoneVal =
                  r.whatsapp_receipt?.customer_phone ||
                  (ca.customer_phone ? String(ca.customer_phone) : '') ||
                  matchedCust?.phone ||
                  '';
                const phoneMissing =
                  r.whatsapp_receipt?.status === 'missing_phone' ||
                  ca.phone_status === 'missing';
                const intentDisplay =
                  INTENT_LABELS[r.intent as VoiceIntent]?.label || r.intent.replace(/_/g, ' ');

                return (
                  <div
                    key={r.action_id}
                    data-testid={`voice-executed-card-${r.action_id}`}
                    className={`bg-white rounded-xl p-3.5 border shadow-sm flex flex-col justify-between gap-2.5 ${
                      isAlreadyUndone ? 'opacity-50 border-red-300' : 'border-green-200'
                    }`}
                  >
                    <div className="space-y-1.5">
                      <div className="flex flex-wrap items-center justify-between gap-1.5">
                        <span
                          className={`text-[10px] font-extrabold uppercase tracking-wider px-2 py-0.5 rounded ${
                            r.intent === 'repayment'
                              ? 'bg-[#DCFCE7] text-[#15803D]'
                              : r.intent === 'credit_sale'
                              ? 'bg-amber-100 text-[#D97706]'
                              : 'bg-[#DCFCE7] text-[#166534]'
                          }`}
                        >
                          {intentDisplay}
                        </span>
                        {exactAmt !== undefined && exactAmt !== null && exactAmt > 0 && (
                          <span className="text-xs font-black text-[#17211B]">
                            {r.intent === 'repayment' ? '-' : ''}₹{formatExactNumber(exactAmt)}
                          </span>
                        )}
                      </div>

                      <h4
                        className={`text-xs font-bold text-[#17211B] ${
                          isAlreadyUndone ? 'line-through' : ''
                        }`}
                      >
                        {r.title}
                      </h4>

                      {/* Structured Customer, Items & Phone Status rows */}
                      {(custName || itemsText || phoneVal || phoneMissing) && (
                        <div className="flex flex-wrap gap-1.5 text-[11px] font-semibold">
                          {custName && (
                            <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-[#F8FAF7] border border-[#E5E7EB] text-[#17211B]">
                              <UserCheck className="w-3 h-3 text-[#166534]" />
                              {custName}
                            </span>
                          )}
                          {itemsText && (
                            <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-[#F8FAF7] border border-[#E5E7EB] text-[#17211B]">
                              <Package className="w-3 h-3 text-[#166534]" />
                              {itemsText}
                            </span>
                          )}
                          {phoneVal ? (
                            <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-emerald-50 border border-emerald-200 text-[#15803D]">
                              <Phone className="w-3 h-3" />
                              ✓ {phoneVal} (PDF Ready)
                            </span>
                          ) : phoneMissing ? (
                            <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-amber-50 border border-amber-300 text-[#B45309]">
                              <AlertTriangle className="w-3 h-3" />
                              No Phone Saved
                            </span>
                          ) : null}
                        </div>
                      )}

                      <p className="text-xs text-[#667085]">{r.detail}</p>
                    </div>

                    {isReversible && (
                      <div className="pt-2 border-t border-gray-100 flex justify-end">
                        {isAlreadyUndone ? (
                          <span className="text-[11px] font-bold text-[#DC2626]">
                            ✓ Reversed (Undone)
                          </span>
                        ) : (
                          <button
                            type="button"
                            data-testid="instant-undo-button"
                            onClick={() => void handleRealUndoTransaction(r.reference_id!, r.intent)}
                            disabled={reversingTxId === r.reference_id}
                            className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-red-50 hover:bg-red-100 text-[#DC2626] border border-red-200 text-[11px] font-bold transition-colors"
                          >
                            <Undo2 className="w-3 h-3" />
                            {reversingTxId === r.reference_id ? 'Reversing...' : 'Instant Undo'}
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
            <span className="text-xs font-bold text-[#166534] mt-1.5 text-center">
              {uiState === 'listening'
                ? conversationState?.listen_mode === 'phone_number'
                  ? `Listening Phone (${Math.min(10, livePhoneDigits.length)}/10)`
                  : `Listening... (Vol: ${micLevel}%)`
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
                ref={inputRef}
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
                placeholder={
                  conversationState?.is_expecting_reply
                    ? conversationState.pending_flow === 'awaiting_customer_phone'
                      ? 'Speak or type 10-digit mobile number (e.g. 9876543210), or type "nahi hai" / "no"'
                      : conversationState.pending_flow === 'awaiting_stock_rates'
                      ? 'Speak or type rates for each item (e.g. "aloo 25, bhindi 65, gobi 45, dhaniya 15, tamatar 38")'
                      : conversationState.pending_flow === 'awaiting_missing_customer'
                      ? 'Speak or type the customer name (e.g. "Arun" or "Suhani")'
                      : 'Speak or type the exact amount (e.g. "145 rupaye")'
                    : dynamicPlaceholder
                }
                className="flex-1 rounded-xl border border-[#E5E7EB] bg-white px-4 py-2.5 text-sm text-[#17211B] placeholder:text-gray-400 focus:border-[#166534] focus:outline-none"
              />
              <div className="flex sm:flex-col gap-2 shrink-0">
                <button
                  type="button"
                  data-testid="voice-direct-submit-button"
                  onClick={() => void handleDirectSpeakAndExecute()}
                  disabled={!transcript.trim() || uiState === 'processing' || uiState === 'executing'}
                  className="inline-flex items-center justify-center gap-1.5 px-4 py-2.5 rounded-xl bg-[#166534] hover:bg-[#14532D] text-white text-xs font-extrabold shadow-sm transition-colors disabled:opacity-50"
                >
                  <Zap className="w-4 h-4 text-[#F59E0B]" />
                  {conversationState?.is_expecting_reply ? 'Send Reply' : 'Direct Save & Speak'}
                </button>
                {!conversationState?.is_expecting_reply && (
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
                )}
              </div>
            </div>
          </div>
        </div>

        {/* Dynamic Shop-Aware Quick Actions (Never injects fake customer data into real accounts!) */}
        {dynamicChips.length > 0 && (
          <div data-testid="dynamic-voice-chips">
            <p className="text-xs font-bold uppercase tracking-wider text-[#667085] mb-2">
              {activeShop?.is_demo
                ? `Demo Quick Actions (${activeShop.category}):`
                : `Quick Actions (${activeShop?.category || 'Your Shop'}):`}
            </p>
            <div className="flex flex-wrap gap-2">
              {(compact ? dynamicChips.slice(0, 4) : dynamicChips).map((chip, idx) => (
                <button
                  key={idx}
                  type="button"
                  onClick={() => {
                    if (chip.executeDirectly) {
                      void handleDirectSpeakAndExecute(chip.command, false);
                    } else {
                      setTranscript(chip.command);
                      transcriptRef.current = chip.command;
                      inputRef.current?.focus();
                      showToast(
                        'info',
                        'Template Filled',
                        'Edit with your real customer/item details and press Enter or Direct Save.'
                      );
                    }
                  }}
                  className={`text-left px-3 py-1.5 rounded-xl text-xs font-bold border transition-all ${
                    chip.tone === 'primary'
                      ? 'bg-[#FEF3C7] text-[#17211B] border-[#F59E0B] hover:bg-amber-200/70'
                      : chip.tone === 'template'
                      ? 'bg-emerald-50/70 text-[#166534] border-dashed border-[#166534] hover:bg-[#DCFCE7]'
                      : 'bg-[#F8FAF7] text-[#17211B] border-[#E5E7EB] hover:border-[#166534]'
                  }`}
                >
                  {chip.label}
                </button>
              ))}
            </div>
          </div>
        )}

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
          editableActions.length > 0 &&
          !conversationState?.is_expecting_reply && (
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
                          {act.customer_name && (() => {
                            const matchedCust = customers.find(
                              (c) =>
                                (act.customer_id && c.id === act.customer_id) ||
                                c.name.toLowerCase() === act.customer_name?.toLowerCase()
                            );
                            const phoneStr = matchedCust?.phone || '';
                            return (
                              <div className="flex flex-wrap items-center gap-2">
                                <UserCheck className="w-4 h-4 text-[#166534]" />
                                <span className="font-bold text-[#17211B]">{act.customer_name}</span>
                                {phoneStr ? (
                                  <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-emerald-50 text-[#15803D] border border-emerald-200">
                                    ✓ {phoneStr}
                                  </span>
                                ) : (
                                  <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-amber-50 text-[#B45309] border border-amber-200">
                                    ⚠ No Phone
                                  </span>
                                )}
                              </div>
                            );
                          })()}

                          {act.amount !== null && act.amount !== undefined && (
                            <div className="flex items-center gap-2">
                              <IndianRupee
                                className={`w-4 h-4 ${
                                  act.intent === 'repayment' ? 'text-[#15803D]' : 'text-[#166534]'
                                }`}
                              />
                              <span
                                className={`font-extrabold ${
                                  act.intent === 'repayment'
                                    ? 'text-[#15803D]'
                                    : act.intent === 'credit_sale'
                                    ? 'text-[#D97706]'
                                    : 'text-[#17211B]'
                                }`}
                              >
                                {act.intent === 'repayment'
                                  ? '-'
                                  : act.intent === 'credit_sale'
                                  ? '+'
                                  : ''}
                                {formatINR(act.amount)}
                              </span>
                            </div>
                          )}

                          {(act.product_name || act.items.length > 0) && (
                            <div className="flex items-center gap-2">
                              <Package className="w-4 h-4 text-[#166534]" />
                              <span className="font-semibold text-[#17211B]">
                                {act.product_name ||
                                  act.items
                                    .map((it) =>
                                      it.quantity ? `${it.name} (${it.quantity} ${it.unit || ''})` : it.name
                                    )
                                    .join(', ')}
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
                                Entry Direction
                              </label>
                              <select
                                value={act.intent}
                                onChange={(e) => {
                                  const nextIntent = e.target.value as 'credit_sale' | 'repayment';
                                  handleUpdateActionField(index, {
                                    intent: nextIntent,
                                    payment_mode: nextIntent === 'credit_sale' ? 'khata' : 'cash',
                                    summary_text:
                                      nextIntent === 'repayment'
                                        ? `Udhaar Repayment / Deduction: ${act.customer_name || '?'} -₹${formatExactNumber(act.amount || 0)}`
                                        : `Udhaar (Credit Sale): ₹${formatExactNumber(act.amount || 0)} to ${act.customer_name || '?'}`,
                                  });
                                }}
                                className="w-full rounded-xl border border-[#E5E7EB] px-3 py-2 text-xs font-semibold bg-white"
                              >
                                <option value="repayment">Repayment / Deduct (-₹)</option>
                                <option value="credit_sale">Add Udhaar (+₹)</option>
                              </select>
                            </div>
                          )}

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
                                min="0.01"
                                step="any"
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
