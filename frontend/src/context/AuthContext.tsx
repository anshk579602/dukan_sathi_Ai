import React, { createContext, useContext, useState, useEffect, useCallback } from 'react';
import { useQueryClient } from '@tanstack/react-query';
import type { User, Shop } from '../types';
import { authApi } from '../services/api';

interface AuthContextValue {
  user: User | null;
  activeShop: Shop | null;
  isLoading: boolean;
  setSession: (token: string, user: User) => void;
  switchShop: (shop: Shop) => void;
  refreshUser: () => Promise<void>;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const queryClient = useQueryClient();
  const [user, setUser] = useState<User | null>(null);
  const [activeShop, setActiveShop] = useState<Shop | null>(null);
  const [isLoading, setIsLoading] = useState<boolean>(true);

  const applyUser = useCallback((u: User, preferActiveShop = false) => {
    setUser(u);
    const savedShopId = localStorage.getItem('dukaansathi_shop_id');
    const matched = preferActiveShop
      ? u.active_shop || u.shops[0] || null
      : u.shops.find((s) => s.id === savedShopId) || u.active_shop || u.shops[0] || null;
    setActiveShop(matched);
    if (matched) {
      localStorage.setItem('dukaansathi_shop_id', matched.id);
    } else {
      localStorage.removeItem('dukaansathi_shop_id');
    }
  }, []);

  const refreshUser = useCallback(async () => {
    const token = localStorage.getItem('dukaansathi_token');
    if (!token) {
      setUser(null);
      setActiveShop(null);
      setIsLoading(false);
      return;
    }
    try {
      const me = await authApi.me();
      applyUser(me, false);
    } catch {
      localStorage.removeItem('dukaansathi_token');
      localStorage.removeItem('dukaansathi_shop_id');
      queryClient.clear();
      setUser(null);
      setActiveShop(null);
    } finally {
      setIsLoading(false);
    }
  }, [applyUser, queryClient]);

  useEffect(() => {
    void refreshUser();
  }, [refreshUser]);

  const setSession = (token: string, newUser: User) => {
    // Strictly clear cached data from any previous account (especially Demo Account)
    queryClient.clear();
    localStorage.setItem('dukaansathi_token', token);
    applyUser(newUser, true);
  };

  const switchShop = (shop: Shop) => {
    queryClient.clear();
    localStorage.setItem('dukaansathi_shop_id', shop.id);
    setActiveShop(shop);
  };

  const logout = async () => {
    try {
      await authApi.logout();
    } catch {
      // ignore logout network errors
    } finally {
      localStorage.removeItem('dukaansathi_token');
      localStorage.removeItem('dukaansathi_shop_id');
      queryClient.clear();
      setUser(null);
      setActiveShop(null);
    }
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        activeShop,
        isLoading,
        setSession,
        switchShop,
        refreshUser,
        logout,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
};

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider');
  return ctx;
}
