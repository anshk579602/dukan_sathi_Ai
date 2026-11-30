/**
 * Exact client-side number formatting & live spoken phone digit counter.
 * Preserves exact non-round amounts and decimals without snapping/rounding.
 */

const DIGIT_WORDS: Record<string, string> = {
  '0': '0', zero: '0', shunya: '0', sunya: '0', shoonya: '0', soona: '0', zeroh: '0',
  'शून्य': '0', 'जीरो': '0', 'ज़ीरो': '0',
  '1': '1', one: '1', ek: '1', aik: '1', ik: '1', 'एक': '1',
  '2': '2', two: '2', do: '2', du: '2', 'दो': '2',
  '3': '3', three: '3', teen: '3', tin: '3', theen: '3', 'तीन': '3',
  '4': '4', four: '4', char: '4', chaar: '4', 'चार': '4',
  '5': '5', five: '5', panch: '5', paanch: '5', paach: '5', pach: '5', 'पांच': '5', 'पाँच': '5',
  '6': '6', six: '6', che: '6', chhe: '6', chhah: '6', chah: '6', chhey: '6', cheh: '6',
  'छह': '6', 'छे': '6', 'छः': '6',
  '7': '7', seven: '7', saat: '7', sat: '7', 'सात': '7',
  '8': '8', eight: '8', aath: '8', ath: '8', aat: '8', 'आठ': '8',
  '9': '9', nine: '9', nau: '9', 'नौ': '9',
};

const CONTEXTUAL_HOMOPHONES: Record<string, string> = {
  oh: '0',
  o: '0',
  to: '2',
  too: '2',
  for: '4',
  ate: '8',
};

const NON_DIGIT_BEFORE_DO = new Set([
  'likh', 'likho', 'jod', 'jodo', 'de', 'kar', 'karo', 'karwa', 'bhej', 'bhejo',
  'bata', 'batao', 'rakh', 'rakho', 'daal', 'dal', 'chada', 'chadha', 'banao',
  'bana', 'hata', 'hatao', 'nikal', 'nikaal', 'kaat', 'kat', 'kaato', 'ghata',
  'ghatao', 'chuka', 'chukta', 'lauta', 'save', 'add', 'update', 'number',
  'phone', 'mobile', 'contact', 'no', 'num', 'लिख', 'जोड़', 'दे', 'कर',
  'काट', 'घटा', 'बता', 'भेज', 'नंबर', 'मोबाइल', 'फोन',
]);

const DEV_MAP: Record<string, string> = {
  '०': '0', '१': '1', '२': '2', '३': '3', '४': '4',
  '५': '5', '६': '6', '७': '7', '८': '8', '९': '9',
};

export function toAsciiDigits(text: string): string {
  return text.replace(/[०-९]/g, (ch) => DEV_MAP[ch] ?? ch);
}

export function formatExactNumber(val: number | undefined | null): string {
  if (val === undefined || val === null || Number.isNaN(val)) return '0';
  if (Number.isInteger(val)) return String(val);
  return Number(val.toFixed(2)).toString();
}

function isClearDigitToken(tok: string): boolean {
  const low = tok.toLowerCase();
  return (
    /^\d+$/.test(tok) ||
    Boolean(DIGIT_WORDS[low]) ||
    low === 'double' ||
    low === 'dabal' ||
    low === 'डबल' ||
    low === 'triple' ||
    low === 'tripal' ||
    low === 'ट्रिपल'
  );
}

export function extractLivePhoneDigits(text: string): string {
  const ascii = toAsciiDigits(text || '');
  const tokens = ascii.match(/\d+|[A-Za-z\u0900-\u097f]+/g) || [];
  let out = '';
  let repeat = 1;

  for (let i = 0; i < tokens.length; i++) {
    const tok = tokens[i];
    const low = tok.toLowerCase();
    if (low === 'double' || low === 'dabal' || low === 'डबल') {
      repeat = 2;
      continue;
    }
    if (low === 'triple' || low === 'tripal' || low === 'ट्रिपल') {
      repeat = 3;
      continue;
    }
    if (/^\d+$/.test(tok)) {
      out += repeat > 1 && tok.length === 1 ? tok.repeat(repeat) : tok;
      repeat = 1;
      continue;
    }
    if ((low === 'do' || low === 'दो') && i > 0 && NON_DIGIT_BEFORE_DO.has(tokens[i - 1].toLowerCase())) {
      repeat = 1;
      continue;
    }
    if (CONTEXTUAL_HOMOPHONES[low]) {
      const prevNum = i > 0 && isClearDigitToken(tokens[i - 1]);
      const nextNum = i + 1 < tokens.length && isClearDigitToken(tokens[i + 1]);
      if (prevNum || nextNum || repeat > 1) {
        out += CONTEXTUAL_HOMOPHONES[low].repeat(repeat);
      }
      repeat = 1;
      continue;
    }
    if (DIGIT_WORDS[low]) {
      out += DIGIT_WORDS[low].repeat(repeat);
      repeat = 1;
      continue;
    }
    repeat = 1;
  }

  if (out.length === 12 && out.startsWith('91')) return out.slice(2);
  if (out.length === 11 && out.startsWith('0')) return out.slice(1);
  return out;
}

export function isValidIndianMobile(digits: string): boolean {
  const clean = (digits || '').replace(/\D/g, '');
  const normalized =
    clean.length === 12 && clean.startsWith('91')
      ? clean.slice(2)
      : clean.length === 11 && clean.startsWith('0')
      ? clean.slice(1)
      : clean;
  return normalized.length === 10 && /^[6-9]\d{9}$/.test(normalized);
}
