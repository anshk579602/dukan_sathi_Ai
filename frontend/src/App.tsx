import React, { useState } from 'react';
import { Routes, Route, Navigate } from 'react-router-dom';
import { useAuth } from './context/AuthContext';
import { BrandLogo } from './components/ui/CommonUI';
import { IntroSplash } from './components/ui/IntroSplash';
import { AppLayout } from './components/layout/AppLayout';
import { AuthPage } from './pages/AuthPage';
import { DashboardPage } from './pages/DashboardPage';
import { VoiceAssistantPage } from './pages/VoiceAssistantPage';
import { CustomersPage } from './pages/CustomersPage';
import { UdhaarLedgerPage } from './pages/UdhaarLedgerPage';
import { InventoryPage } from './pages/InventoryPage';
import { TransactionsPage } from './pages/TransactionsPage';
import { ExpensesPage } from './pages/ExpensesPage';
import { ExcelManagerPage } from './pages/ExcelManagerPage';
import { ReportsPage, SettingsPage } from './pages/ReportsAndSettingsPages';

export const App: React.FC = () => {
  const { user, isLoading } = useAuth();
  const [showSplash, setShowSplash] = useState(true);

  const mainContent = isLoading ? (
    <div className="min-h-screen bg-[#F8FAF7] flex items-center justify-center">
      <div className="text-center space-y-4 animate-fade-up">
        <div className="flex justify-center">
          <BrandLogo size="xl" animated showRipple />
        </div>
        <div>
          <p className="text-base font-extrabold text-[#17211B]">DukaanSathi AI</p>
          <p className="text-xs font-medium text-[#667085] mt-0.5">
            Bolkar hisaab, bina rukawat dukaan...
          </p>
        </div>
      </div>
    </div>
  ) : !user ? (
    <AuthPage />
  ) : (
    <Routes>
      <Route element={<AppLayout />}>
        <Route path="/" element={<DashboardPage />} />
        <Route path="/voice" element={<VoiceAssistantPage />} />
        <Route path="/customers" element={<CustomersPage />} />
        <Route path="/ledger" element={<UdhaarLedgerPage />} />
        <Route path="/inventory" element={<InventoryPage />} />
        <Route path="/excel" element={<ExcelManagerPage />} />
        <Route path="/transactions" element={<TransactionsPage />} />
        <Route path="/expenses" element={<ExpensesPage />} />
        <Route path="/reports" element={<ReportsPage />} />
        <Route path="/settings" element={<SettingsPage />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  );

  return (
    <>
      {showSplash && <IntroSplash onComplete={() => setShowSplash(false)} />}
      {mainContent}
    </>
  );
};

export default App;
