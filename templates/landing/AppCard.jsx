import React from 'react';
import { Card } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { motion } from "framer-motion";
import { useQuery } from '@tanstack/react-query';
// {{APP_LIST_ADAPTER}} — înlocuiește cu apiClient al organizației (clienți SaaS legacy)
import { 
  Box, Briefcase, MessageSquare, Code, BarChart3, Users, 
  DollarSign, Settings, FileText, Mail, Calendar, Database,
  Shield, Zap, Globe, Layers
} from "lucide-react";
import { cn } from "@/lib/utils";
import { getGradientCSS } from "@/utils/gradients";

const iconMap = {
  Box, Briefcase, MessageSquare, Code, BarChart3, Users,
  DollarSign, Settings, FileText, Mail, Calendar, Database,
  Shield, Zap, Globe, Layers
};

export default function AppCard({ application, onClick }) {
  const IconComponent = iconMap[application.icon] || Box;
  const { data: categories = [] } = useQuery({
    queryKey: ['categories'],
    queryFn: () => api.applications.categories(), // {{APP_LIST_ENDPOINT}}
    staleTime: 5 * 60 * 1000,
  });
  
  const categoryConfig = categories.find(c => c.value === application.category);
  const gradientCSS = getGradientCSS(categoryConfig?.gradient);
  const isNoColor = categoryConfig?.gradient === 'none';

  const statusColors = {
    active: "bg-emerald-100 text-emerald-700",
    maintenance: "bg-amber-100 text-amber-700",
    deprecated: "bg-slate-100 text-slate-700"
  };

  return (
    <motion.div
      whileHover={{ y: -4, scale: 1.02 }}
      whileTap={{ scale: 0.98 }}
      transition={{ type: "spring", stiffness: 400, damping: 25 }}
    >
      <Card 
        onClick={onClick}
        className="relative overflow-hidden cursor-pointer group h-48 border-0 shadow-lg hover:shadow-2xl transition-shadow duration-300"
      >
        {/* Background gradient */}
        <div 
          className="absolute inset-0"
          style={{ background: gradientCSS, opacity: isNoColor ? 0.3 : 0.9 }}
        />
        
        {/* Background image overlay */}
        {application.image_url && (
          <div 
            className="absolute inset-0 bg-cover bg-center"
            style={{ 
              backgroundImage: `url(${application.image_url})`,
              opacity: isNoColor ? 0.95 : 0.2,
              filter: isNoColor ? 'none' : 'none',
              mixBlendMode: isNoColor ? 'normal' : 'overlay'
            }}
          />
        )}
        
        {/* Decorative circles */}
        {!isNoColor && (
          <>
            <div className="absolute -top-12 -right-12 w-32 h-32 bg-white/10 rounded-full blur-2xl" />
            <div className="absolute -bottom-8 -left-8 w-24 h-24 bg-white/10 rounded-full blur-xl" />
          </>
        )}
        
        {/* Content */}
        <div className="relative h-full p-6 flex flex-col justify-between">
          {/* Text readability overlay for no-color mode */}
          {isNoColor && (
            <div className="absolute inset-x-0 bottom-0 h-2/3 bg-gradient-to-t from-black/60 to-transparent rounded-b-xl" />
          )}
          <div className="relative flex items-start justify-between">
            <div className="p-3 bg-white/20 backdrop-blur-sm rounded-xl">
              <IconComponent className="w-6 h-6 text-white" />
            </div>
            {application.status && application.status !== 'active' && (
              <Badge className={cn("text-xs font-medium", statusColors[application.status])}>
                {application.status}
              </Badge>
            )}
          </div>
          
          <div className="relative">
            <h3 className="text-xl font-bold text-white mb-1 group-hover:translate-x-1 transition-transform">
              {application.name}
            </h3>
            <p className="text-white/70 text-sm line-clamp-2">
              {application.description}
            </p>
          </div>
        </div>
        
        {/* Hover effect overlay */}
        <div className="absolute inset-0 bg-black/0 group-hover:bg-black/10 transition-colors duration-300" />
      </Card>
    </motion.div>
  );
}