import React from 'react';
import { useQuery } from '@tanstack/react-query';
import { Mic, History, CheckCircle2, Clock } from 'lucide-react';
import { voiceApi } from '../services/api';
import { PageHeader, formatDateTime, EmptyState } from '../components/ui/CommonUI';
import { VoiceAssistantPanel } from '../components/voice/VoiceAssistantPanel';
import { DynamicVoiceGuide } from '../components/voice/DynamicVoiceGuide';

export const DashboardPage: React.FC = () => {
  const { data: history = [], isLoading } = useQuery({
    queryKey: ['voiceHistory'],
    queryFn: () => voiceApi.history(),
  });

  return (
    <div className="space-y-6">
      <PageHeader
        title="Voice Copilot Studio (बोलकर हिसाब)"
        subtitle="Speak naturally while weighing goods or serving customers — multi-action & conversational commands work automatically"
        badge="VOICE-FIRST"
      />

      {/* Dedicated Voice-First Capture & Multi-Turn Conversational Panel */}
      <VoiceAssistantPanel />

      {/* Dynamic Shop-Aware Voice Guide + Recent Voice Commands Log */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <DynamicVoiceGuide />

        <div className="lg:col-span-2 bg-white rounded-2xl border border-[#E5E7EB] p-5">
          <div className="flex items-center justify-between mb-4">
            <div className="flex items-center gap-2">
              <History className="w-5 h-5 text-[#166534]" />
              <h3 className="text-base font-bold text-[#17211B]">Recent Voice Commands Log</h3>
            </div>
            <span className="text-xs text-[#667085]">{history.length} command(s)</span>
          </div>

          {isLoading ? (
            <p className="text-xs text-[#667085]">Loading command logs...</p>
          ) : history.length === 0 ? (
            <EmptyState
              icon={<Mic className="w-6 h-6" />}
              title="No voice commands recorded yet"
              description="Tap the microphone above or type a natural command in Hindi, Hinglish, or English to start."
            />
          ) : (
            <div className="divide-y divide-[#E5E7EB] max-h-96 overflow-y-auto">
              {history.map((item) => (
                <div
                  key={item.id}
                  className="py-3 flex flex-col sm:flex-row sm:items-center justify-between gap-2"
                >
                  <div className="space-y-0.5">
                    <p className="text-sm font-bold text-[#17211B]">
                      &ldquo;{item.raw_transcript}&rdquo;
                    </p>
                    <div className="flex flex-wrap items-center gap-2 text-xs text-[#667085]">
                      <span className="uppercase font-semibold">{item.detected_language}</span>
                      <span>•</span>
                      <span>{item.actions.length} action(s)</span>
                      <span>•</span>
                      <span>{formatDateTime(item.created_at)}</span>
                    </div>
                  </div>
                  <div className="shrink-0">
                    {item.status === 'executed' ? (
                      <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-xs font-bold bg-[#DCFCE7] text-[#15803D]">
                        <CheckCircle2 className="w-3.5 h-3.5" />
                        Executed
                      </span>
                    ) : (
                      <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-xs font-bold bg-[#FEF3C7] text-[#D97706]">
                        <Clock className="w-3.5 h-3.5" />
                        {item.status}
                      </span>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
