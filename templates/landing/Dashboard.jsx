import React, { useState, useEffect } from 'react';
// {{DATA_CLIENT}} — înlocuiește cu apiClient al organizației (clienți SaaS legacy)
import { useQuery } from '@tanstack/react-query';
import { Input } from "@/components/ui/input";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Search, Grid3X3 } from "lucide-react";
import { motion, AnimatePresence } from "framer-motion";
import { createPageUrl } from "@/utils";
import { useNavigate } from "react-router-dom";
import AppCard from "@/components/ui/AppCard";
import { usePageSettings } from "@/lib/SiteSettingsContext";
import { Skeleton } from "@/components/ui/skeleton";
import EmptyState from "@/components/ui/EmptyState";
import { cn } from "@/lib/utils";

export default function Dashboard() {
  const navigate = useNavigate();
  const [searchQuery, setSearchQuery] = useState('');
  const [selectedCategory, setSelectedCategory] = useState('all');
  const [user, setUser] = useState(null);
  const { getText, backgroundImage, backgroundColor } = usePageSettings('Dashboard');

  useEffect(() => {
    import.meta.env.DEV && console.warn('{{DATA_CLIENT}}: auth.me placeholder') // TODO conectare auth organizației
  }, []);

  const { data: applications = [], isLoading } = useQuery({
    queryKey: ['applications', user?.email],
    queryFn: () => api.applications.list('-created_date', user?.email), // {{APP_LIST_ENDPOINT}}
    refetchInterval: 30000, // Auto-refresh la 30 secunde
    enabled: !!user,
  });

  // Filter applications based on user role
  const filteredApps = applications.filter(app => {
    const matchesSearch = app.name?.toLowerCase().includes(searchQuery.toLowerCase()) ||
      app.description?.toLowerCase().includes(searchQuery.toLowerCase());
    const matchesCategory = selectedCategory === 'all' || app.category === selectedCategory;
    
    // Role-based filtering
    const userRole = user?.role || 'user';
    const allowedRoles = app.allowed_roles || [];
    const hasAccess = allowedRoles.length === 0 || allowedRoles.includes(userRole);
    
    return matchesSearch && matchesCategory && hasAccess;
  });

  const { data: dbCategories = [] } = useQuery({
    queryKey: ['categories', 'active'],
    queryFn: () => api.categories.filter({ is_active: true }), // {{CATEGORIES_ENDPOINT}}
    staleTime: 5 * 60 * 1000, // 5 minute cache
    refetchInterval: 30000, // Auto-refresh la 30 secunde
  });

  const categories = [
    { value: 'all', label: 'Toate' },
    ...dbCategories.map(cat => ({
      value: cat.value,
      label: cat.label
    }))
  ];

  const handleAppClick = (app) => {
    // Toate aplicațiile merg prin AppWorkspace (pattern identic).
    // AppWorkspace shows video tutorials, docs, forms, tickets, and a
    // "Deschide aplicatia" button that navigates to the app_url route.
    navigate(createPageUrl('AppWorkspace') + `?appId=${app.id}`);
  };

  if (isLoading) {
    return (
      <div className="min-h-screen bg-gradient-to-br from-slate-50 via-white to-slate-100">
        {/* Skeleton cu layout stabil — imită gridul de AppCard-uri */}
        <div className="max-w-7xl mx-auto px-4 sm:px-6 py-8 sm:py-12" aria-busy="true" aria-live="polite">
          <div className="grid grid-cols-2 gap-3 md:grid-cols-4 md:gap-4">
            {[0, 1, 2, 3, 4, 5, 6, 7].map((i) => (
              <div key={i} className="rounded-xl border bg-card p-4">
                <Skeleton className="h-12 w-12 rounded-full mb-3" />
                <Skeleton className="h-4 w-3/4 mb-2" />
                <Skeleton className="h-3 w-1/2" />
              </div>
            ))}
          </div>
        </div>
      </div>
    );
  }

  return (
    <div 
      className={cn(
        "min-h-screen",
        !backgroundColor && !backgroundImage && "bg-gradient-to-br from-slate-50 via-white to-slate-100"
      )}
      style={{
        backgroundColor: backgroundColor || undefined,
        backgroundImage: backgroundImage ? `url(${backgroundImage})` : undefined,
        backgroundSize: backgroundImage ? 'cover' : undefined,
        backgroundPosition: backgroundImage ? 'center' : undefined,
      }}
    >
      {/* Header Section */}
      <div className="bg-white/80 backdrop-blur-lg border-b border-slate-200 sticky top-0 z-10">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 py-4 sm:py-6">
          <div className="flex flex-col gap-4 sm:gap-6 lg:flex-row lg:items-center lg:justify-between">
            <div>
              <h1 className="text-xl sm:text-2xl lg:text-3xl font-bold text-slate-900 page-title">
                {getText('Catalog Aplicatii', 'title')}
              </h1>
              <p className="text-sm sm:text-base text-slate-500 mt-1 page-subtitle">
                {getText('Selecteaza o aplicatie pentru a accesa resurse si a crea cereri', 'subtitle')}
              </p>
            </div>
            
            <div className="flex flex-col sm:flex-row gap-3 sm:gap-4">
              <div className="relative">
                <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 sm:w-5 sm:h-5 text-slate-400" />
                <Input
                  placeholder="Cauta aplicatii..."
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  className="pl-9 sm:pl-10 w-full sm:w-72 bg-white text-base"
                />
              </div>
            </div>
          </div>
          
          {/* Category Tabs */}
          <div className="mt-4 sm:mt-6 overflow-x-auto -mx-4 px-4 sm:mx-0 sm:px-0 pb-2 scrollbar-hide">
            <Tabs value={selectedCategory} onValueChange={setSelectedCategory}>
              <TabsList className="bg-secondary p-1 flex flex-nowrap w-max sm:w-auto justify-start">
                {categories.map(cat => (
                  <TabsTrigger
                    key={cat.value}
                    value={cat.value}
                    className="data-[state=active]:bg-background data-[state=active]:shadow-sm text-xs sm:text-sm whitespace-nowrap px-2 sm:px-4"
                  >
                    {cat.label}
                  </TabsTrigger>
                ))}
              </TabsList>
            </Tabs>
          </div>
        </div>
      </div>

      {/* Apps Grid */}
      <div className="max-w-7xl mx-auto px-4 sm:px-6 py-4 sm:py-8">
        <AnimatePresence mode="wait">
          {filteredApps.length === 0 ? (
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              className="text-center py-16"
            >
              {/* 2026-11-02: migrat la EmptyState partajat (restanță audit) */}
              <EmptyState
                icon={Grid3X3}
                title="Nicio aplicatie gasita"
                description="Incearca sa modifici criteriile de cautare"
              />
            </motion.div>
          ) : (
            <motion.div
              initial={{ opacity: 0, y: 20 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0 }}
              className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 xl:grid-cols-4 gap-4 sm:gap-6"
            >
              {filteredApps.map((app, index) => (
                <motion.div
                  key={app.id}
                  initial={{ opacity: 0, y: 20 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ delay: index * 0.05 }}
                >
                  <AppCard 
                    application={app} 
                    onClick={() => handleAppClick(app)} 
                  />
                </motion.div>
              ))}
            </motion.div>
          )}
        </AnimatePresence>
      </div>
    </div>
  );
}