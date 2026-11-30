import React from 'react';
import { Sparkles } from 'lucide-react';
import { useQuery } from '@tanstack/react-query';
import { useAuth } from '../../context/AuthContext';
import { customersApi, inventoryApi } from '../../services/api';
import { getDynamicVoiceGuide } from '../../utils/shopVoiceSuggestions';

export const DynamicVoiceGuide: React.FC = () => {
  const { activeShop } = useAuth();

  const { data: customers = [] } = useQuery({
    queryKey: ['customers', activeShop?.id],
    queryFn: () => customersApi.list(),
    enabled: Boolean(activeShop?.id),
  });

  const { data: products = [] } = useQuery({
    queryKey: ['products', activeShop?.id],
    queryFn: () => inventoryApi.list(),
    enabled: Boolean(activeShop?.id),
  });

  const guideItems = getDynamicVoiceGuide({
    shop: activeShop,
    customers,
    products,
  });

  return (
    <div
      data-testid="dynamic-voice-guide"
      className="bg-white rounded-2xl border border-[#E5E7EB] p-5 space-y-3"
    >
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Sparkles className="w-4 h-4 text-[#F59E0B]" />
          <h3 className="text-sm font-extrabold text-[#17211B] uppercase tracking-wider">
            Voice Guide ({activeShop?.category || 'Your Shop'})
          </h3>
        </div>
        <span className="text-[11px] font-semibold text-[#166534] bg-[#DCFCE7] px-2 py-0.5 rounded-full">
          Hindi • Hinglish • English
        </span>
      </div>
      <p className="text-xs text-[#667085] leading-relaxed">
        Speak naturally for your {activeShop?.category?.toLowerCase() || 'shop'} — DukaanSathi AI
        preserves exact figures, follows up on rates &amp; mobile numbers, and updates your ledger.
      </p>

      <div className="grid grid-cols-1 gap-2 text-xs">
        {guideItems.map((item) => (
          <div
            key={item.title}
            className="p-2.5 rounded-xl bg-[#F8FAF7] border border-[#E5E7EB] space-y-1"
          >
            <strong className="text-[#166534] block">{item.title}</strong>
            <p className="text-[#17211B] font-medium italic">{item.example}</p>
            <p className="text-[11px] text-[#667085]">{item.description}</p>
          </div>
        ))}
      </div>
    </div>
  );
};
