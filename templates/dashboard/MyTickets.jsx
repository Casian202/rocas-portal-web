import React, { useState, useEffect } from 'react';
// {{DATA_CLIENT}} — înlocuiește cu apiClient al organizației
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { useWebSocket } from '@/lib/WebSocketContext';
import { toast } from 'sonner';
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Search, Ticket, Plus } from "lucide-react";
import { Skeleton } from "@/components/ui/skeleton";
import EmptyState from "@/components/ui/EmptyState";
import { Link, useNavigate } from "react-router-dom";
import { createPageUrl } from "@/utils";
import { motion, AnimatePresence } from "framer-motion";
import TicketCard from "@/components/ui/TicketCard";
import { usePageSettings } from "@/lib/SiteSettingsContext";
import { cn } from "@/lib/utils";

export default function MyTickets() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [user, setUser] = useState(null);
  const [searchQuery, setSearchQuery] = useState('');
  const [statusFilter, setStatusFilter] = useState('all');
  const [typeFilter, setTypeFilter] = useState('all');
  const { getText, backgroundImage, backgroundColor } = usePageSettings('MyTickets');
  const { subscribe, unsubscribe, on, isConnected } = useWebSocket();

  useEffect(() => {
    import.meta.env.DEV && console.warn('{{DATA_CLIENT}}: auth.me placeholder') // TODO conectare auth organizației
  }, []);

  // WebSocket: Subscribe to user's tickets and listen for status changes
  useEffect(() => {
    if (!user?.email || !isConnected) return;

    // Subscribe to user's room for their tickets
    subscribe(`user_${user.email}`);

    // Listen for new tickets created by this user (broadcast event)
    const unsubscribeCreated = on('ticket.created', (data) => {
      if (data.requester_email === user.email) {
        console.log('[WS MyTickets] New ticket created:', data);
        queryClient.invalidateQueries({ queryKey: ['my-tickets', user.email] });
      }
    });

    // Listen for status changes
    const unsubscribeStatus = on('ticket.status_changed', (data) => {
      console.log('[WS MyTickets] Status changed:', data);
      
      // Update cache directly for instant UI update
      queryClient.setQueryData(['my-tickets', user.email], (oldData) => {
        if (!oldData) return oldData;
        return oldData.map(ticket => 
          ticket.id === data.ticket_id 
            ? { ...ticket, status: data.new_status }
            : ticket
        );
      });
      
      // Also invalidate to refetch fresh data
      queryClient.invalidateQueries({ queryKey: ['my-tickets', user.email] });
      
      toast.info('Status actualizat', {
        description: `Tichetul a fost actualizat la: ${data.new_status}`
      });
    });

    // Listen for ticket updates
    const unsubscribeUpdate = on('ticket.updated', (data) => {
      console.log('[WS MyTickets] Ticket updated:', data);
      queryClient.invalidateQueries({ queryKey: ['my-tickets', user.email] });
    });

    // Listen for ticket claimed
    const unsubscribeClaimed = on('ticket.claimed', (data) => {
      console.log('[WS MyTickets] Ticket claimed:', data);
      queryClient.invalidateQueries({ queryKey: ['my-tickets', user.email] });
      toast.info('Tichet preluat', {
        description: `${data.claimed_by_name} a preluat tichetul`
      });
    });

    // Listen for reopen decisions
    const unsubscribeReopenDecided = on('ticket.reopen_decided', (data) => {
      console.log('[WS MyTickets] Reopen decided:', data);
      queryClient.invalidateQueries({ queryKey: ['my-tickets', user.email] });
      if (data.approved) {
        toast.success('Cerere aprobata', {
          description: 'Tichetul a fost redeschis'
        });
      } else {
        toast.error('Cerere refuzata', {
          description: data.reject_reason
        });
      }
    });

    // Listen pentru agent assigned
    const unsubscribeAgentAssigned = on('ticket.agent_assigned', (data) => {
      console.log('[WS MyTickets] Agent assigned:', data);
      queryClient.invalidateQueries({ queryKey: ['my-tickets', user.email] });
      toast.info('Agent asignat', {
        description: `${data.agent_name} a fost asignat tichetului`
      });
    });

    // Listen pentru priority changed
    const unsubscribePriorityChanged = on('ticket.priority_changed', (data) => {
      console.log('[WS MyTickets] Priority changed:', data);
      queryClient.invalidateQueries({ queryKey: ['my-tickets', user.email] });
      toast.info('Prioritate actualizata', {
        description: `Prioritatea a fost schimbata la: ${data.priority}`
      });
    });

    // Listen pentru resolved
    const unsubscribeResolved = on('ticket.resolved', (data) => {
      console.log('[WS MyTickets] Ticket resolved:', data);
      queryClient.invalidateQueries({ queryKey: ['my-tickets', user.email] });
      toast.success('Tichet rezolvat');
    });

    // Listen pentru closed
    const unsubscribeClosed = on('ticket.closed', (data) => {
      console.log('[WS MyTickets] Ticket closed:', data);
      queryClient.invalidateQueries({ queryKey: ['my-tickets', user.email] });
      toast.success('Tichet inchis');
    });

    // Listen pentru reopened
    const unsubscribeReopened = on('ticket.reopened', (data) => {
      console.log('[WS MyTickets] Ticket reopened:', data);
      queryClient.invalidateQueries({ queryKey: ['my-tickets', user.email] });
      toast.success('Tichet redeschis');
    });

    return () => {
      unsubscribe(`user_${user.email}`);
      unsubscribeCreated();
      unsubscribeStatus();
      unsubscribeUpdate();
      unsubscribeClaimed();
      unsubscribeReopenDecided();
      unsubscribeAgentAssigned();
      unsubscribePriorityChanged();
      unsubscribeResolved();
      unsubscribeClosed();
      unsubscribeReopened();
    };
  }, [user?.email, isConnected, subscribe, unsubscribe, on, queryClient]);

  const { data: tickets = [], isLoading } = useQuery({
    queryKey: ['my-tickets', user?.email],
    queryFn: () => api.tickets?.filter( // {{DATA_ENDPOINT}} — adaptează la entitatea organizației

      { requester_email: user?.email },
      '-created_date'
    ),
    enabled: !!user?.email,
    refetchInterval: isConnected ? 30000 : 5000, // 30s cu WS activ, 5s fallback fara WS
  });

  const filteredTickets = tickets.filter(ticket => {
    const matchesSearch = ticket.title?.toLowerCase().includes(searchQuery.toLowerCase()) ||
      ticket.application_name?.toLowerCase().includes(searchQuery.toLowerCase());
    
    // Better status matching
    let matchesStatus = false;
    if (statusFilter === 'all') {
      matchesStatus = true;
    } else if (statusFilter === 'open') {
      matchesStatus = ticket.status === 'open' || ticket.status === 'in_progress';
    } else if (statusFilter === 'resolved') {
      matchesStatus = ticket.status === 'resolved' || ticket.status === 'closed';
    } else {
      matchesStatus = ticket.status === statusFilter;
    }
    
    const matchesType = typeFilter === 'all' || ticket.ticket_type === typeFilter;
    return matchesSearch && matchesStatus && matchesType;
  });

  const statusCounts = {
    all: tickets.length,
    new: tickets.filter(t => t.status === 'new').length,
    open: tickets.filter(t => t.status === 'open' || t.status === 'in_progress').length,
    pending: tickets.filter(t => t.status === 'pending').length,
    resolved: tickets.filter(t => t.status === 'resolved' || t.status === 'closed').length,
    closed: tickets.filter(t => t.status === 'closed').length
  };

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
      {/* Header */}
      <div className="bg-white/80 backdrop-blur-lg border-b border-slate-200 sticky top-0 z-10">
        <div className="max-w-6xl mx-auto px-4 sm:px-6 py-4 sm:py-6">
          <div className="flex flex-col gap-4 sm:gap-6 lg:flex-row lg:items-center lg:justify-between">
            <div>
              <h1 className="text-xl sm:text-2xl lg:text-3xl font-bold text-slate-900 page-title">{getText('Cererile mele', 'title')}</h1>
              <p className="text-sm sm:text-base text-slate-500 mt-1 page-subtitle">
                {getText('Vizualizeaza si gestioneaza toate cererile tale', 'subtitle')}
              </p>
            </div>
            
            <Button asChild className="w-full sm:w-auto">
              <Link to={createPageUrl('Dashboard')}>
                <Plus className="w-4 h-4 mr-2" />
                Cerere noua
              </Link>
            </Button>
          </div>

          {/* Filters */}
          <div className="mt-4 sm:mt-6 flex flex-col sm:flex-row gap-3 sm:gap-4">
            <div className="relative flex-1">
              <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 sm:w-5 sm:h-5 text-slate-400" />
              <Input
                placeholder="Cauta cereri..."
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                className="pl-9 sm:pl-10 bg-white text-base"
              />
            </div>
            
            <Select value={typeFilter} onValueChange={setTypeFilter}>
              <SelectTrigger className="w-full sm:w-48 bg-white min-h-[44px] sm:min-h-9" aria-label="Filtru tip">
                <SelectValue placeholder="Tip" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="all">Toate tipurile</SelectItem>
                <SelectItem value="service_request">Cerere serviciu</SelectItem>
                <SelectItem value="incident">Incident</SelectItem>
                <SelectItem value="change_request">Cerere schimbare</SelectItem>
                <SelectItem value="problem">Problema</SelectItem>
              </SelectContent>
            </Select>
          </div>

          {/* Status Tabs — scroll orizontal fără scrollbar (UX audit) */}
          <div className="mt-4 overflow-x-auto -mx-4 px-4 sm:mx-0 sm:px-0 scrollbar-hide">
            <Tabs value={statusFilter} onValueChange={setStatusFilter}>
              <TabsList className="bg-secondary flex flex-nowrap w-max sm:w-auto justify-start">
                {[
                  { key: 'all', label: 'Toate', count: statusCounts.all },
                  { key: 'new', label: 'Noi', count: statusCounts.new },
                  { key: 'open', label: 'Deschise', count: statusCounts.open },
                  { key: 'pending', label: 'Asteptare', count: statusCounts.pending },
                  { key: 'resolved', label: 'Rezolvate', count: statusCounts.resolved },
                  { key: 'closed', label: 'Inchise', count: statusCounts.closed },
                ].map(t => (
                  <TabsTrigger
                    key={t.key}
                    value={t.key}
                    className="data-[state=active]:bg-background text-xs sm:text-sm whitespace-nowrap px-3 sm:px-4 min-h-[44px] sm:min-h-9 cursor-pointer"
                  >
                    {t.label} ({t.count})
                  </TabsTrigger>
                ))}
              </TabsList>
            </Tabs>
          </div>
        </div>
      </div>

      {/* Tickets List */}
      <div className="max-w-6xl mx-auto px-4 sm:px-6 py-4 sm:py-8">
        {isLoading ? (
          /* Skeleton cu layout stabil (pattern reference) — elimină saltul de layout la încărcare */
          <div className="space-y-4" aria-busy="true" aria-live="polite">
            {[0, 1, 2, 3].map((i) => (
              <div key={i} className="rounded-xl border bg-card p-3 sm:p-4 space-y-3">
                <div className="flex items-center gap-2">
                  <Skeleton className="h-4 w-16" />
                  <Skeleton className="h-4 w-20" />
                </div>
                <Skeleton className="h-5 w-3/4" />
                <div className="flex items-center gap-3">
                  <Skeleton className="h-3 w-24" />
                  <Skeleton className="h-3 w-32" />
                  <Skeleton className="h-3 w-20" />
                </div>
              </div>
            ))}
          </div>
        ) : filteredTickets.length === 0 ? (
          <EmptyState
            icon={Ticket}
            title={tickets.length === 0 ? 'Nicio cerere inca' : 'Nicio cerere gasita'}
            description={tickets.length === 0
              ? 'Creeaza prima ta cerere selectand o aplicatie din catalog'
              : 'Incearca sa modifici filtrele de cautare'
            }
            action={tickets.length === 0 ? (
              <Button asChild>
                <Link to={createPageUrl('Dashboard')}>
                  Deschide catalogul
                </Link>
              </Button>
            ) : undefined}
          />
        ) : (
          /* FIX 2026-11-02: AnimatePresence învăluia containerul, itemii nu aveau exit — tichetele dispareau instant la schimbarea filtrului. */
          <div className="space-y-4">
            <AnimatePresence>
              {filteredTickets.map((ticket, index) => (
                <motion.div
                  key={ticket.id}
                  layout
                  initial={{ opacity: 0, y: 20 }}
                  animate={{ opacity: 1, y: 0 }}
                  exit={{ opacity: 0 }}
                  transition={{ delay: Math.min(index * 0.05, 0.4) }}
                >
                  <TicketCard
                    ticket={ticket}
                    onClick={() => navigate(createPageUrl('TicketDetails') + `?ticketId=${ticket.id}`)}
                  />
                </motion.div>
              ))}
            </AnimatePresence>
          </div>
        )}
      </div>
    </div>
  );
}