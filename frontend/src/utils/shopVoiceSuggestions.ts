import type { Shop, Customer, Product } from '../types';

export interface VoiceQuickChip {
  label: string;
  command: string;
  /** True for safe read-only/utility commands or demo presets; false fills the input box without mutating real data */
  executeDirectly: boolean;
  tone?: 'primary' | 'default' | 'template';
}

export interface VoiceGuideItem {
  title: string;
  example: string;
  description: string;
}

export type ShopProfileType = 'sabzi' | 'cafe' | 'kirana' | 'dairy' | 'medical' | 'general';

export function detectShopProfile(shop?: Shop | null): ShopProfileType {
  const cat = (shop?.category || '').toLowerCase();
  if (cat.includes('sabzi') || cat.includes('vegetable') || cat.includes('fruit')) return 'sabzi';
  if (cat.includes('cafe') || cat.includes('tea') || cat.includes('snack') || cat.includes('bakery')) return 'cafe';
  if (cat.includes('dairy') || cat.includes('milk')) return 'dairy';
  if (cat.includes('medical') || cat.includes('chemist') || cat.includes('pharma')) return 'medical';
  if (cat.includes('kirana') || cat.includes('grocery') || cat.includes('provision')) return 'kirana';
  return 'general';
}

const DEMO_MODE_CHIPS: Record<'kirana' | 'sabzi' | 'cafe', VoiceQuickChip[]> = {
  kirana: [
    {
      label: '🔥 3-in-1 Demo (Udhaar + Jama + Low Stock)',
      command:
        'Ramesh ke khaate mein 250 rupaye chini aur dal ke likh do, Aman ne aaj 100 rupaye udhaar wapas diye, aur pyaj ka stock kam hai.',
      executeDirectly: true,
      tone: 'primary',
    },
    {
      label: '📝 Demo Udhaar (Ramesh +₹230)',
      command: 'Ramesh ko 230 rupaye chini udhaar diya.',
      executeDirectly: true,
    },
    {
      label: '💵 Demo Repayment (Aman -₹125 UPI)',
      command: 'Aman ne 125 rupaye upi se wapas diye.',
      executeDirectly: true,
    },
    {
      label: '📊 Aaj ki Sale Suno',
      command: 'Aaj kitni sale hui?',
      executeDirectly: true,
    },
    {
      label: '⚠️ Low Stock Check',
      command: 'Kaunsa maal kam hai?',
      executeDirectly: true,
    },
  ],
  sabzi: [
    {
      label: '🥦 Bulk Sabzi Stock (5 Items + Auto Rates)',
      command:
        'mere paas aaj 30 kg aloo , 15 kg bhindi , 30 kg gobi , 10 kg dhaniya or 30 kg tamatar h',
      executeDirectly: true,
      tone: 'primary',
    },
    {
      label: '📝 Demo Udhaar (Raju +₹145)',
      command: 'Raju ko 145 rupaye tamatar udhaar diya.',
      executeDirectly: true,
    },
    {
      label: '💵 Demo Jama (Kanta -₹75)',
      command: 'Kanta ne 75 rupaye wapas diye.',
      executeDirectly: true,
    },
    {
      label: '📊 Aaj ki Sale Suno',
      command: 'Aaj kitni sale hui?',
      executeDirectly: true,
    },
    {
      label: '⚠️ Low Stock Check',
      command: 'Kaunsa maal kam hai?',
      executeDirectly: true,
    },
  ],
  cafe: [
    {
      label: '🔥 3-in-1 Cafe Demo',
      command:
        'Rahul ke khaate mein 145 rupaye chai aur maggi ke likh do, Priya ne 75 rupaye wapas diye, aur maggi ka stock kam hai.',
      executeDirectly: true,
      tone: 'primary',
    },
    {
      label: '☕ Cafe Item Entry (Rahul ne chini li)',
      command: 'Rahul ne chini li',
      executeDirectly: true,
    },
    {
      label: '💵 Demo UPI Repayment (Vikash -₹99)',
      command: 'Vikash ne 99 rupaye upi se wapas diye.',
      executeDirectly: true,
    },
    {
      label: '📊 Aaj ki Sale Suno',
      command: 'Aaj kitni sale hui?',
      executeDirectly: true,
    },
    {
      label: '⚠️ Low Stock Check',
      command: 'Kaunsa maal kam hai?',
      executeDirectly: true,
    },
  ],
};

/**
 * Generate safe, shop-aware quick chips.
 * - Real accounts NEVER get hardcoded fake customers/transactions that mutate their database.
 * - Real accounts get safe query/utility chips, chips referencing their actual existing customers,
 *   and non-executing voice templates tailored to their registered shop category when starting fresh.
 * - Dedicated Demo Accounts (is_demo === true) retain interactive demo showcase chips.
 */
export function getQuickActionChips(params: {
  shop?: Shop | null;
  customers: Customer[];
  products: Product[];
}): VoiceQuickChip[] {
  const { shop, customers, products } = params;
  const profile = detectShopProfile(shop);

  if (shop?.is_demo) {
    const demoKey = profile === 'sabzi' ? 'sabzi' : profile === 'cafe' ? 'cafe' : 'kirana';
    return DEMO_MODE_CHIPS[demoKey];
  }

  const chips: VoiceQuickChip[] = [
    {
      label: '📊 Daily Hisaab / Sale',
      command: 'Aaj kitni sale hui?',
      executeDirectly: true,
      tone: 'primary',
    },
    {
      label: '⚠️ Low Stock Check',
      command: 'Kaunsa maal kam hai?',
      executeDirectly: true,
    },
  ];

  // Dynamic real-customer chips ONLY when the user actually has customers in their shop
  const topDueCustomer = customers.find((c) => c.current_balance > 0) || customers[0];
  if (topDueCustomer) {
    chips.push({
      label: `📒 Balance (${topDueCustomer.name})`,
      command: `${topDueCustomer.name} ka udhaar kitna hai?`,
      executeDirectly: true,
    });
    chips.push({
      label: `🧾 WhatsApp Receipt (${topDueCustomer.name})`,
      command: `${topDueCustomer.name} ko whatsapp par receipt bhejo`,
      executeDirectly: true,
    });
  }

  // Non-executing shop-category starter templates (populate input box for editing — zero fake data injected!)
  if (products.length === 0) {
    const stockTemplate =
      profile === 'sabzi'
        ? 'mere paas aaj 30 kg aloo, 15 kg bhindi, 20 kg tamatar hai'
        : profile === 'cafe'
        ? 'mere paas aaj 50 piece samosa, 20 packet maggi aur 10 litre milk hai'
        : profile === 'dairy'
        ? 'mere paas aaj 30 litre milk, 10 kg dahi aur 5 kg paneer hai'
        : profile === 'medical'
        ? 'mere paas aaj 20 packet paracetamol aur 15 bottle syrup hai'
        : 'mere paas aaj 25 kg chini, 20 kg atta aur 10 litre tel hai';

    chips.push({
      label: '📦 Template: Bulk Stock + Rates',
      command: stockTemplate,
      executeDirectly: false,
      tone: 'template',
    });
  }

  if (customers.length === 0) {
    const khataTemplate =
      profile === 'sabzi'
        ? '<Customer Name> ka khata banao aur usme 50 rupaye bhindi ke jod do'
        : profile === 'cafe'
        ? '<Customer Name> ka khata banao aur usme 145 rupaye chai snacks ke jod do'
        : profile === 'dairy'
        ? '<Customer Name> ka khata banao aur usme 125 rupaye doodh ke jod do'
        : '<Customer Name> ka khata banao aur usme 230 rupaye samaan ke jod do';

    chips.push({
      label: '👤 Template: New Khata + Entry',
      command: khataTemplate,
      executeDirectly: false,
      tone: 'template',
    });
  }

  chips.push(
    {
      label: '📊 Open Excel',
      command: 'Excel file kholo',
      executeDirectly: true,
    },
    {
      label: '↩️ Undo Last Entry',
      command: 'Pichli entry undo karo',
      executeDirectly: true,
    }
  );

  return chips;
}

export function getDynamicInputPlaceholder(shop?: Shop | null): string {
  const profile = detectShopProfile(shop);
  if (profile === 'sabzi') {
    return 'Speak or type naturally: "mere paas aaj 30 kg aloo, 15 kg bhindi hai" or "<Customer> ka khata banao aur usme 50 rupaye bhindi ke jod do"';
  }
  if (profile === 'cafe') {
    return 'Speak or type naturally: "<Customer> ne chini li", "<Customer> ke khaate mein 145 rupaye chai ke likh do", or "aaj kitni sale hui?"';
  }
  if (profile === 'dairy') {
    return 'Speak or type naturally: "<Customer> ke khaate mein 125 rupaye milk ke likh do" or "mere paas aaj 30 litre milk hai"';
  }
  if (profile === 'medical') {
    return 'Speak or type naturally: "<Customer> ke khaate mein 165 rupaye medicine ke likh do" or "aaj kitni sale hui?"';
  }
  return 'Speak or type naturally in Hindi, Hinglish, or English: add bulk stock, create a customer khata, record exact udhaar/repayments, or ask daily hisaab';
}

export function getDynamicVoiceGuide(params: {
  shop?: Shop | null;
  customers: Customer[];
  products: Product[];
}): VoiceGuideItem[] {
  const { shop, customers, products } = params;
  const profile = detectShopProfile(shop);
  const sampleCust = customers[0]?.name || '<Customer Name>';
  const sampleItem =
    products[0]?.name ||
    (profile === 'sabzi'
      ? 'bhindi'
      : profile === 'cafe'
      ? 'chai / chini'
      : profile === 'dairy'
      ? 'milk'
      : profile === 'medical'
      ? 'medicine'
      : 'chini');

  const bulkExample =
    profile === 'sabzi'
      ? '"Mere paas aaj 30 kg aloo, 15 kg bhindi, 30 kg gobi aur 10 kg dhaniya hai"'
      : profile === 'cafe'
      ? '"Mere paas aaj 50 piece samosa, 20 packet maggi aur 10 litre milk hai"'
      : profile === 'dairy'
      ? '"Mere paas aaj 30 litre doodh, 10 kg dahi aur 5 kg paneer hai"'
      : profile === 'medical'
      ? '"Mere paas aaj 25 packet syrup aur 40 piece tablets hai"'
      : '"Mere paas aaj 25 kg chini, 15 kg dal aur 30 kg atta hai"';

  const items: VoiceGuideItem[] = [
    {
      title: 'Bulk Stock + Auto Rate Follow-Up',
      example: bulkExample,
      description: 'Adds all items at once and automatically asks for each item rate in your language.',
    },
    {
      title: 'New Customer + Khata + Phone Capture',
      example: `"${sampleCust} ka khata banao aur usme 145 rupaye ${sampleItem} ke jod do"`,
      description: 'Creates the khata, records exact amount, and patiently asks for their 10-digit mobile number.',
    },
    {
      title: 'Natural Item & Exact Amount Udhaar',
      example: `"${sampleCust} ne ${sampleItem} li" / "${sampleCust} ko 230 rupaye udhaar likh do"`,
      description: 'Understands exact non-round numbers (230, 145, 165, 75, 99) and auto-triggers WhatsApp receipt.',
    },
    {
      title: 'Repayment (Cash / UPI)',
      example: `"${sampleCust} ne 125 rupaye UPI se wapas diye"`,
      description: 'Deducts exact repayment and automatically prepares the updated PDF receipt.',
    },
    {
      title: 'WhatsApp Receipt & Balance Check',
      example: `"${sampleCust} ka udhaar kitna hai?" / "${sampleCust} ko whatsapp par receipt bhejo"`,
      description: 'Checks pending dues or sends PDF receipt (alerts at top if phone is missing).',
    },
    {
      title: 'Daily Hisaab, Low Stock & Undo',
      example: '"Aaj kitni sale hui?" / "Kaunsa maal kam hai?" / "Pichli entry undo karo"',
      description: 'Hands-free closing summary, low-stock alerts, live Excel opening, and instant reversal.',
    },
  ];

  return items;
}
