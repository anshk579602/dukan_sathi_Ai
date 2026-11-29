import React from 'react';
import { useQuery } from '@tanstack/react-query';
import { Mic, History, CheckCircle2, Clock, Sparkles } from 'lucide-react';
import { voiceApi } from '../services/api';
import { PageHeader, formatDateTime, EmptyState } from '../components/ui/CommonUI';
import { VoiceAssistantPanel } from '../components/voice/VoiceAssistantPanel';

export const VoiceAssistantPage: React.FC = () => {
  const { data: history = [], isLoading } = useQuery({
    queryKey: ['voiceHistory'],
    queryFn: () => voiceApi.history(),
  });

  return (
    <div className="space-y-6">
      <PageHeader
        title="Voice Assistant Studio"
        subtitle="Speak naturally in Hindi, Hinglish, or English — update multiple business records in one go"
        badge="CORE USP"
      />

      <VoiceAssistantPanel />

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="bg-white rounded-2xl border border-[#E5E7EB] p-5 space-y-4">
          <div className="flex items-center gap-2">
            <Sparkles className="w-5 h-5 text-[#F59E0B]" />
            <h3 className="text-base font-bold text-[#17211B]">Supported Command Guide</h3>
          </div>
          <p className="text-xs text-[#667085] leading-relaxed">
            DukaanSathi AI parses compound shopkeeper commands into validated independent actions:
          </p>
          <ul className="space-y-2.5 text-xs text-[#17211B]">
            <li className="p-2.5 rounded-xl bg-[#F8FAF7] border border-[#E5E7EB]">
              <strong className="text-[#166534] block">Multi-Action (3-in-1):</strong>
              &ldquo;Ramesh ke khaate mein 250 rupaye chini aur dal ke likh do, Aman ne aaj 100
              rupaye udhaar wapas diye, aur pyaj ka stock kam hai.&rdquo;
            </li>
            <li className="p-2.5 rounded-xl bg-[#F8FAF7] border border-[#E5E7EB]">
              <strong className="text-[#166534] block">Credit Sale (Udhaar):</strong>
              &ldquo;Ramesh ko 250 rupaye ka samaan udhaar diya.&rdquo;
            </li>
            <li className="p-2.5 rounded-xl bg-[#F8FAF7] border border-[#E5E7EB]">
              <strong className="text-[#166534] block">Udhaar Repayment:</strong>
              &ldquo;Aman ne 100 rupaye wapas diye.&rdquo;
            </li>
            <li className="p-2.5 rounded-xl bg-[#F8FAF7] border border-[#E5E7EB]">
              <strong className="text-[#166534] block">Stock Count & Alert:</strong>
              &ldquo;Pyaj ka stock 5 kilo hai.&rdquo; / &ldquo;Milk ka stock kam hai.&rdquo;
            </li>
            <li className="p-2.5 rounded-xl bg-[#F8FAF7] border border-[#E5E7EB]">
              <strong className="text-[#166534] block">Queries & Reminders:</strong>
              &ldquo;Aaj kitni sale hui?&rdquo; / &ldquo;Ramesh ko payment reminder bhejne ke liye
              message draft karo.&rdquo;
            </li>
          </ul>
        </div>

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
              description="Try speaking or clicking one of the sample Hindi/Hinglish voice commands above."
            />
          ) : (
            <div className="divide-y divide-[#E5E7EB]">
              {history.map((item) => (
                <div
                  key={item.id}
                  className="py-3.5 flex flex-col sm:flex-row sm:items-center justify-between gap-2"
                >
                  <div className="space-y-1">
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
