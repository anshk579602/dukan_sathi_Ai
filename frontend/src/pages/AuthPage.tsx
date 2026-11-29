import React, { useState } from 'react';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import { Mic, ShieldCheck, Sparkles, Store, ArrowRight } from 'lucide-react';
import { authApi, extractErrorMessage } from '../services/api';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import { BrandLogo } from '../components/ui/CommonUI';

const loginSchema = z.object({
  phone_or_email: z.string().min(3, 'Enter valid phone number or email'),
  password: z.string().min(6, 'Password must be at least 6 characters'),
});

const registerSchema = z.object({
  full_name: z.string().min(2, 'Enter your full name'),
  phone: z.string().min(10, 'Enter a valid 10-digit mobile number').max(15),
  email: z.string().email('Invalid email').optional().or(z.literal('')),
  password: z.string().min(6, 'Password must be at least 6 characters'),
  shop_name: z.string().min(2, 'Enter your shop name'),
  shop_category: z.string().min(2, 'Select shop category'),
  seed_demo_data: z.boolean().default(true),
});

type LoginFormValues = z.infer<typeof loginSchema>;
type RegisterFormValues = z.infer<typeof registerSchema>;

export const AuthPage: React.FC = () => {
  const { setSession } = useAuth();
  const { showToast } = useToast();
  const [mode, setMode] = useState<'login' | 'register'>('register');
  const [submitting, setSubmitting] = useState(false);

  const loginForm = useForm<LoginFormValues>({
    resolver: zodResolver(loginSchema),
    defaultValues: {
      phone_or_email: '',
      password: '',
    },
  });

  const registerForm = useForm<RegisterFormValues>({
    resolver: zodResolver(registerSchema),
    defaultValues: {
      full_name: '',
      phone: '',
      email: '',
      password: '',
      shop_name: 'Apna Kirana & Provision Store',
      shop_category: 'Kirana & General Store',
      seed_demo_data: true,
    },
  });

  const onLoginSubmit = async (values: LoginFormValues) => {
    setSubmitting(true);
    try {
      const res = await authApi.login(values);
      setSession(res.access_token, res.user);
      showToast('success', 'Swagat Hai!', `Logged in to ${res.user.active_shop?.name || 'DukaanSathi'}`);
    } catch (err) {
      showToast('error', 'Login Failed', extractErrorMessage(err));
    } finally {
      setSubmitting(false);
    }
  };

  const onRegisterSubmit = async (values: RegisterFormValues) => {
    setSubmitting(true);
    try {
      const res = await authApi.register({
        ...values,
        email: values.email || undefined,
      });
      setSession(res.access_token, res.user);
      showToast(
        'success',
        'DukaanSathi Ready!',
        `Welcome ${res.user.full_name}! Your shop "${res.user.active_shop?.name}" is active.`
      );
    } catch (err) {
      showToast('error', 'Registration Failed', extractErrorMessage(err));
    } finally {
      setSubmitting(false);
    }
  };

  const handleInstantDemoLaunch = async () => {
    setSubmitting(true);
    const randomPhone = `98${Math.floor(10000000 + Math.random() * 89999999)}`;
    try {
      const res = await authApi.register({
        full_name: 'Rajesh Kumar (Demo Shopkeeper)',
        phone: randomPhone,
        password: 'DemoPassword123',
        shop_name: 'Laxmi Kirana & General Store',
        shop_category: 'Kirana & General Store',
        seed_demo_data: true,
      });
      setSession(res.access_token, res.user);
      showToast(
        'success',
        'Live Hackathon Demo Ready!',
        'Ramesh, Aman, Chini, Dal & Pyaj pre-loaded. Try the 3-in-1 voice command!'
      );
    } catch (err) {
      showToast('error', 'Demo Launch Error', extractErrorMessage(err));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#F8FAF7] flex flex-col lg:flex-row">
      {/* Left Hero Column */}
      <div className="lg:w-1/2 bg-[#166534] text-white p-8 sm:p-12 lg:p-16 flex flex-col justify-between">
        <div className="animate-fade-up">
          <div className="flex items-center gap-4 mb-6">
            <BrandLogo size="xl" animated showRipple />
            <div>
              <div className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-white/15 border border-white/20 text-xs font-bold">
                <Sparkles className="w-4 h-4 text-[#F59E0B] animate-pulse" />
                <span>VOICE-FIRST BUSINESS COPILOT FOR BHARAT</span>
              </div>
              <p className="text-xs text-green-200 mt-1.5 font-medium">
                Live Voice AI • Multi-Action Khata • Auto-Synced Excel Workbook
              </p>
            </div>
          </div>

          <h1 className="text-3xl sm:text-5xl font-extrabold tracking-tight mt-6 leading-tight">
            DukaanSathi <span className="text-[#F59E0B]">AI</span>
          </h1>
          <p className="text-xl sm:text-2xl font-bold text-green-100 mt-2">
            &ldquo;Bolkar hisaab, bina rukawat dukaan.&rdquo;
          </p>
          <p className="text-sm sm:text-base text-green-100/90 mt-4 max-w-xl leading-relaxed">
            One voice command. Multiple business updates. Zero unnecessary typing. Built for kirana
            stores, vegetable vendors, street stalls, and small cafes.
          </p>

          {/* Example Multi-Action Scenario Showcase */}
          <div className="mt-8 bg-white/10 backdrop-blur-sm border border-white/20 rounded-2xl p-5 space-y-3">
            <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-[#F59E0B]">
              <Mic className="w-4 h-4" />
              <span>Live Example Command</span>
            </div>
            <p className="text-sm sm:text-base font-semibold italic text-white">
              &ldquo;Ramesh ke khaate mein 250 rupaye chini aur dal ke likh do, Aman ne aaj 100
              rupaye udhaar wapas diye, aur pyaj ka stock kam hai.&rdquo;
            </p>
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5 pt-2 text-xs">
              <div className="bg-white/15 rounded-xl p-2.5">
                <span className="font-bold text-amber-300 block">1. Credit Sale</span>
                <span>Ramesh +₹250 (Chini, Dal)</span>
              </div>
              <div className="bg-white/15 rounded-xl p-2.5">
                <span className="font-bold text-green-300 block">2. Repayment</span>
                <span>Aman -₹100 Udhaar Wapas</span>
              </div>
              <div className="bg-white/15 rounded-xl p-2.5">
                <span className="font-bold text-red-200 block">3. Low-Stock Alert</span>
                <span>Pyaj flagged Low Stock</span>
              </div>
            </div>
          </div>
        </div>

        <div className="mt-8 pt-6 border-t border-white/15 flex flex-wrap items-center justify-between gap-4 text-xs text-green-100">
          <div className="flex items-center gap-2">
            <ShieldCheck className="w-4 h-4 text-[#F59E0B]" />
            <span>Shop-Isolated Khata • Paise-Exact Accounting • Immutable Audit Ledger</span>
          </div>
        </div>
      </div>

      {/* Right Auth Form Column */}
      <div className="lg:w-1/2 flex items-center justify-center p-6 sm:p-12">
        <div className="max-w-md w-full bg-white rounded-2xl border border-[#E5E7EB] shadow-sm p-6 sm:p-8">
          {/* Instant 1-Click Hackathon Demo Button */}
          <div className="mb-6 p-4 rounded-2xl bg-[#FEF3C7]/70 border border-[#F59E0B] flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <div>
              <span className="text-xs font-extrabold uppercase tracking-wider text-[#D97706] block">
                Evaluator / Hackathon Mode
              </span>
              <p className="text-xs text-[#17211B] font-medium mt-0.5">
                Launch instantly with Ramesh, Aman & Kirana Stock pre-configured.
              </p>
            </div>
            <button
              type="button"
              data-testid="instant-demo-button"
              onClick={() => void handleInstantDemoLaunch()}
              disabled={submitting}
              className="inline-flex items-center justify-center gap-1.5 px-4 py-2.5 rounded-xl bg-[#166534] hover:bg-[#14532D] text-white text-xs font-bold shrink-0 shadow-sm"
            >
              <span>1-Click Live Demo</span>
              <ArrowRight className="w-3.5 h-3.5" />
            </button>
          </div>

          {/* Mode Switch Tabs */}
          <div className="grid grid-cols-2 gap-2 p-1 bg-[#F8FAF7] rounded-xl border border-[#E5E7EB] mb-6">
            <button
              type="button"
              onClick={() => setMode('register')}
              className={`py-2 rounded-lg text-xs font-bold transition-all ${
                mode === 'register'
                  ? 'bg-[#166534] text-white shadow-sm'
                  : 'text-[#667085] hover:text-[#17211B]'
              }`}
            >
              New Dukaan (Register)
            </button>
            <button
              type="button"
              onClick={() => setMode('login')}
              className={`py-2 rounded-lg text-xs font-bold transition-all ${
                mode === 'login'
                  ? 'bg-[#166534] text-white shadow-sm'
                  : 'text-[#667085] hover:text-[#17211B]'
              }`}
            >
              Existing Shop (Login)
            </button>
          </div>

          {mode === 'register' ? (
            <form onSubmit={registerForm.handleSubmit(onRegisterSubmit)} className="space-y-4">
              <div>
                <label className="block text-xs font-bold text-[#17211B] mb-1">
                  Shopkeeper Full Name *
                </label>
                <input
                  type="text"
                  {...registerForm.register('full_name')}
                  placeholder="e.g. Rajesh Sharma"
                  className="w-full rounded-xl border border-[#E5E7EB] px-3.5 py-2.5 text-sm focus:border-[#166534] focus:outline-none"
                />
                {registerForm.formState.errors.full_name && (
                  <p className="text-xs text-[#DC2626] mt-1">
                    {registerForm.formState.errors.full_name.message}
                  </p>
                )}
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-bold text-[#17211B] mb-1">
                    Mobile Number *
                  </label>
                  <input
                    type="text"
                    {...registerForm.register('phone')}
                    placeholder="9876543210"
                    className="w-full rounded-xl border border-[#E5E7EB] px-3.5 py-2.5 text-sm focus:border-[#166534] focus:outline-none"
                  />
                  {registerForm.formState.errors.phone && (
                    <p className="text-xs text-[#DC2626] mt-1">
                      {registerForm.formState.errors.phone.message}
                    </p>
                  )}
                </div>

                <div>
                  <label className="block text-xs font-bold text-[#17211B] mb-1">
                    Password *
                  </label>
                  <input
                    type="password"
                    {...registerForm.register('password')}
                    placeholder="Min 6 chars"
                    className="w-full rounded-xl border border-[#E5E7EB] px-3.5 py-2.5 text-sm focus:border-[#166534] focus:outline-none"
                  />
                  {registerForm.formState.errors.password && (
                    <p className="text-xs text-[#DC2626] mt-1">
                      {registerForm.formState.errors.password.message}
                    </p>
                  )}
                </div>
              </div>

              <div>
                <label className="block text-xs font-bold text-[#17211B] mb-1">
                  Dukaan / Shop Name *
                </label>
                <div className="relative">
                  <Store className="w-4 h-4 text-[#667085] absolute left-3.5 top-3" />
                  <input
                    type="text"
                    {...registerForm.register('shop_name')}
                    placeholder="e.g. Sharma Kirana Store"
                    className="w-full rounded-xl border border-[#E5E7EB] pl-10 pr-3.5 py-2.5 text-sm focus:border-[#166534] focus:outline-none"
                  />
                </div>
                {registerForm.formState.errors.shop_name && (
                  <p className="text-xs text-[#DC2626] mt-1">
                    {registerForm.formState.errors.shop_name.message}
                  </p>
                )}
              </div>

              <div>
                <label className="block text-xs font-bold text-[#17211B] mb-1">
                  Shop Category
                </label>
                <select
                  {...registerForm.register('shop_category')}
                  className="w-full rounded-xl border border-[#E5E7EB] px-3.5 py-2.5 text-sm bg-white focus:border-[#166534] focus:outline-none"
                >
                  <option value="Kirana & General Store">Kirana & General Store</option>
                  <option value="Fruits & Vegetable Vendor">Fruits & Vegetable Vendor</option>
                  <option value="Dairy & Milk Parlour">Dairy & Milk Parlour</option>
                  <option value="Tea Stall & Cafe">Tea Stall & Cafe</option>
                  <option value="Medical & Chemist">Medical & Chemist</option>
                </select>
              </div>

              <label className="flex items-start gap-2.5 p-3 rounded-xl bg-[#F8FAF7] border border-[#E5E7EB] cursor-pointer">
                <input
                  type="checkbox"
                  {...registerForm.register('seed_demo_data')}
                  className="mt-0.5 rounded text-[#166534] focus:ring-[#166534]"
                />
                <span className="text-xs text-[#17211B]">
                  <strong>Pre-load Demo Customers & Stock:</strong> Adds Ramesh, Aman, Chini, Dal,
                  and Pyaj so you can immediately test voice commands.
                </span>
              </label>

              <button
                type="submit"
                disabled={submitting}
                className="w-full py-3 rounded-xl bg-[#166534] hover:bg-[#14532D] text-white text-sm font-bold shadow-sm transition-colors disabled:opacity-50"
              >
                {submitting ? 'Creating Shop...' : 'Create Shop & Start DukaanSathi'}
              </button>
            </form>
          ) : (
            <form onSubmit={loginForm.handleSubmit(onLoginSubmit)} className="space-y-4">
              <div>
                <label className="block text-xs font-bold text-[#17211B] mb-1">
                  Mobile Number or Email
                </label>
                <input
                  type="text"
                  {...loginForm.register('phone_or_email')}
                  placeholder="Enter registered phone or email"
                  className="w-full rounded-xl border border-[#E5E7EB] px-3.5 py-2.5 text-sm focus:border-[#166534] focus:outline-none"
                />
                {loginForm.formState.errors.phone_or_email && (
                  <p className="text-xs text-[#DC2626] mt-1">
                    {loginForm.formState.errors.phone_or_email.message}
                  </p>
                )}
              </div>

              <div>
                <label className="block text-xs font-bold text-[#17211B] mb-1">Password</label>
                <input
                  type="password"
                  {...loginForm.register('password')}
                  placeholder="Enter your password"
                  className="w-full rounded-xl border border-[#E5E7EB] px-3.5 py-2.5 text-sm focus:border-[#166534] focus:outline-none"
                />
                {loginForm.formState.errors.password && (
                  <p className="text-xs text-[#DC2626] mt-1">
                    {loginForm.formState.errors.password.message}
                  </p>
                )}
              </div>

              <button
                type="submit"
                disabled={submitting}
                className="w-full py-3 rounded-xl bg-[#166534] hover:bg-[#14532D] text-white text-sm font-bold shadow-sm transition-colors disabled:opacity-50"
              >
                {submitting ? 'Signing In...' : 'Sign In to Dukaan'}
              </button>
            </form>
          )}
        </div>
      </div>
    </div>
  );
};
