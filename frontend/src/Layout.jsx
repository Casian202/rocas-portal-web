import React, { useState, useEffect } from 'react';
import { api } from '@/api/apiClient';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { Link, useNavigate } from 'react-router-dom';
import { createPageUrl } from "@/utils";
import { Button } from "@/components/ui/button";
import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import { useSiteSettings } from '@/lib/SiteSettingsContext';
import { useAuthContext as useAuth } from '@/lib/AuthContext';
import { useWebSocket } from '@/lib/WebSocketContext';
import axios from 'axios';
import { toast } from 'sonner';
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Sheet, SheetContent, SheetTitle } from "@/components/ui/sheet";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  LayoutGrid, Ticket, LogOut, User,
  Menu, X, ChevronDown, Shield, Paintbrush, BarChart3, Lock, Eye, EyeOff, RefreshCw,
  ArrowRightLeft, Check, Loader2, FileText, Cpu, Key
} from "lucide-react";
import { cn } from "@/lib/utils";
import ThemeSelector from "@/components/user/ThemeSelector";
import { DialogFooter } from "@/components/ui/dialog";
import { Textarea } from "@/components/ui/textarea";

export default function Layout({ children, currentPageName }) {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const { user, logout } = useAuth();
  const [isMobileMenuOpen, setIsMobileMenuOpen] = useState(false);
  const [isAgent, setIsAgent] = useState(false);
  const { settings } = useSiteSettings();

  // Schimbare parola - doar pentru Digitalizare Admin
  const [showPasswordDialog, setShowPasswordDialog] = useState(false);
  const [passwordForm, setPasswordForm] = useState({ current: '', new: '', confirm: '' });
  const [showPasswordFields, setShowPasswordFields] = useState({ current: false, new: false, confirm: false });
  const [isChangingPassword, setIsChangingPassword] = useState(false);
  
  // Transfer request popup
  const [showTransferPopup, setShowTransferPopup] = useState(false);
  const [pendingTransfer, setPendingTransfer] = useState(null);
  const [transferRefuseReason, setTransferRefuseReason] = useState('');
  const [isProcessingTransfer, setIsProcessingTransfer] = useState(false);
  
  // WebSocket pentru real-time notifications
  const { on, isConnected } = useWebSocket();
  
  // Site name si logo din setari sau default
  const siteName = settings?.site?.siteName || 'RoCasScan';
  const logoUrl = settings?.site?.logoUrl;

  // Actualizeaza titlul si favicon-ul paginii in browser tab
  useEffect(() => {
    document.title = siteName;
    
    // Actualizeaza favicon-ul daca exista logo
    if (logoUrl) {
      let link = document.querySelector("link[rel~='icon']");
      if (!link) {
        link = document.createElement('link');
        link.rel = 'icon';
        document.head.appendChild(link);
      }
      link.href = logoUrl;
    }
  }, [siteName, logoUrl]);

  // Verifica daca userul este agent
  useEffect(() => {
    const checkAgentStatus = async () => {
      if (user?.email) {
        try {
          const response = await axios.get(`/api/user/agent-status/${encodeURIComponent(user.email)}`);
          setIsAgent(response.data.is_agent);
        } catch (err) {
          console.log('Agent check error:', err);
        }
      }
    };
    checkAgentStatus();
  }, [user?.email]);

  // Heartbeat pentru a mentine statusul "Online"
  useEffect(() => {
    if (!user?.email) return;

    // Trimite heartbeat imediat la mount
    const sendHeartbeat = async () => {
      try {
        await axios.post('/api/users/heartbeat', { user_email: user.email });
      } catch (err) {
        console.log('Heartbeat error:', err);
      }
    };

    sendHeartbeat();

    // Apoi trimite la fiecare 2 minute (120000ms) pentru a ramane sub limita de 15 minute
    const interval = setInterval(sendHeartbeat, 120000);

    return () => clearInterval(interval);
  }, [user?.email]);
  
  // WebSocket: Listen pentru notificari in timp real
  useEffect(() => {
    if (!isConnected) return;
    
    const unsubscribe = on('notification.new', (data) => {
      console.log('[WS] New notification received:', data);
      
      // Invalidate notifications query pentru a refetch
      queryClient.invalidateQueries({ queryKey: ['notifications'] });
      
      // Afiseaza toast notification
      if (data.notification) {
        toast.info(data.notification.title, {
          description: data.notification.message
        });
      }
    });
    
    return unsubscribe;
  }, [isConnected, on, queryClient]);

  // WebSocket: Listen pentru transfer requests
  useEffect(() => {
    if (!isConnected || !user?.email) return;
    
    const unsubscribe = on('ticket.transfer_request', (data) => {
      console.log('[WS] Transfer request received:', data);
      console.log('[WS] Current user:', user);
      
      // Mesajul personal este deja filtrat pentru user-ul curent 
      // (WebSocket-ul trimite direct catre target_agent.email)
      // Deci nu mai verificam target_agent_id, afisam popup-ul direct
      setPendingTransfer(data);
      setShowTransferPopup(true);
      
      // Sound notification
      try {
        const audio = new Audio('/notification.mp3');
        audio.play().catch(() => {});
      } catch (e) {}
    });
    
    return unsubscribe;
  }, [isConnected, on, user?.email]);

  // Handle transfer decision
  const handleTransferDecision = async (accept) => {
    if (!pendingTransfer) return;
    
    setIsProcessingTransfer(true);
    try {
      await axios.post(`/api/tickets/${pendingTransfer.ticket_id}/transfer-decision`, {
        accept,
        refuse_reason: accept ? '' : transferRefuseReason,
        user_email: user?.email
      });
      
      if (accept) {
        toast.success('Transfer acceptat', {
          description: `Ati preluat tichetul "${pendingTransfer.ticket_title}"`,
          action: {
            label: 'Deschide',
            onClick: () => navigate(`/ticket/${pendingTransfer.ticket_id}`)
          }
        });
      } else {
        toast.info('Transfer refuzat');
      }
      
      setShowTransferPopup(false);
      setPendingTransfer(null);
      setTransferRefuseReason('');
    } catch (error) {
      toast.error(error.response?.data?.detail || 'Eroare la procesarea transferului');
    } finally {
      setIsProcessingTransfer(false);
    }
  };

  const { data: notifications = [] } = useQuery({
    queryKey: ['notifications', user?.email],
    queryFn: () => api.notifications.filter({ user_email: user?.email }, '-created_date', 20),
    enabled: !!user?.email,
    refetchInterval: 30000 // Fallback polling
  });

  const markAsReadMutation = useMutation({
    mutationFn: (notificationId) => api.notifications.update(notificationId, { is_read: true }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['notifications'] })
  });

  const markAllAsReadMutation = useMutation({
    mutationFn: async () => {
      const unread = notifications.filter(n => !n.is_read);
      await Promise.all(unread.map(n => 
        api.notifications.update(n.id, { is_read: true })
      ));
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['notifications'] })
  });

  const handleLogout = () => {
    logout();
  };

  // Verifica daca utilizatorul este Digitalizare Admin
  const isDigitalizareAdmin = user?.email === 'digitalizare@portal.com';

  // Schimbare parola
  const handleChangePassword = async () => {
    if (passwordForm.new !== passwordForm.confirm) {
      toast.error('Parolele nu coincid!');
      return;
    }

    if (passwordForm.new.length < 6) {
      toast.error('Parola noua trebuie sa aiba cel putin 6 caractere!');
      return;
    }

    try {
      setIsChangingPassword(true);
      const token = localStorage.getItem('admin_token');

      await axios.post('/api/users/change-password', {
        current_password: passwordForm.current,
        new_password: passwordForm.new
      }, {
        headers: { Authorization: `Bearer ${token}` }
      });

      toast.success('Parola a fost schimbata cu succes!');
      setShowPasswordDialog(false);
      setPasswordForm({ current: '', new: '', confirm: '' });
    } catch (error) {
      toast.error(error.response?.data?.detail || 'Eroare la schimbarea parolei');
    } finally {
      setIsChangingPassword(false);
    }
  };

  // Hierarhia accesului: super-admin > admin > agent > user
  const isSuperAdmin = user?.is_super_admin === true ||
                       user?.email === 'digitalizare@portal.com' ||
                       user?.email === 'casy_toadere@yahoo.ro';
  const isAdmin = user?.role === 'admin' || isSuperAdmin;

  const navItems = [
    { name: 'Dashboard', label: 'Catalog', icon: LayoutGrid },
    { name: 'MyTickets', label: 'Cererile mele', icon: Ticket },
  ];

  // procas: dashboard, dispozitive — push-uri de pagini per-modul: navItems.push({ name, label, icon }) (pattern: templates/_reference)
  // Full-screen editors: hide navigation entirely
  if (currentPageName === 'CanvasEditor' /* rocas-viewer */) {
    return <>{children}</>;
  }

  return (
    <div className="min-h-screen bg-slate-50 flex flex-col">
      {/* Top Navigation */}
      <nav className="bg-white border-b border-slate-200 sticky top-0 z-50 shrink-0">
        <div className="max-w-7xl mx-auto px-4 sm:px-6">
          <div className="flex items-center justify-between h-16">
            {/* Logo & Brand — gap mic pe mobil (8px rupea layout-ul cu 3 acțiuni la dreapta) */}
            <div className="flex items-center gap-2 sm:gap-8 min-w-0">
              <Link to={createPageUrl('Dashboard')} className="flex items-center gap-3">
                {logoUrl ? (
                  <img 
                    src={logoUrl} 
                    alt="Logo Site" 
                    className="w-10 h-10 object-contain rounded-xl"
                  />
                ) : (
                  <div className="w-10 h-10 bg-gradient-to-br from-blue-600 to-indigo-600 rounded-xl flex items-center justify-center">
                    <LayoutGrid className="w-5 h-5 text-white" />
                  </div>
                )}
                <span className="font-bold text-xl text-slate-900 hidden sm:block">
                  {siteName}
                </span>
              </Link>

              {/* Desktop Navigation */}
              <div className="hidden md:flex items-center gap-1">
                {navItems.map((item) => {
                  const Icon = item.icon;
                  const isActive = currentPageName === item.name;
                  return (
                    <Link
                      key={item.name}
                      to={createPageUrl(item.name)}
                      className={cn(
                        "flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium transition-colors",
                        isActive
                          ? "bg-blue-50 text-blue-700"
                          : "text-slate-600 hover:bg-muted"
                      )}
                    >
                      <Icon className="w-4 h-4" />
                      {item.label}
                    </Link>
                  );
                })}
              </div>
            </div>

            {/* Right Side */}
            <div className="flex items-center gap-1 sm:gap-2">
              {/* rocas-nu-este-bell — re-activeaza dupa copierea componentei (v. templates/_reference) */}

              {/* User Menu */}
              <DropdownMenu>
                <DropdownMenuTrigger asChild>
                  <Button variant="ghost" className="flex items-center gap-2 px-2 min-h-[44px] min-w-[44px]" aria-label="Meniu profil">
                    <Avatar className="w-8 h-8">
                      <AvatarFallback className="bg-blue-100 text-blue-700 text-sm">
                        {user?.full_name?.charAt(0) || user?.username?.charAt(0) || 'U'}
                      </AvatarFallback>
                    </Avatar>
                    <span className="hidden sm:block text-sm font-medium text-slate-700 max-w-[120px] truncate">
                      {user?.full_name || user?.username || user?.name}
                    </span>
                    <ChevronDown className="hidden sm:block w-4 h-4 text-slate-400" />
                  </Button>
                </DropdownMenuTrigger>
                <DropdownMenuContent align="end" className="w-60 sm:w-56">
                  <div className="px-3 py-2">
                    <p className="text-sm font-medium">{user?.full_name || user?.username || user?.name}</p>
                    {user?.department && (
                      <p className="text-xs text-slate-500">{user?.department}</p>
                    )}
                    {(user?.is_super_admin || user?.email === 'digitalizare@portal.com') ? (
                      <span className="inline-block mt-1 px-2 py-0.5 bg-purple-100 text-purple-700 text-xs rounded-full">
                        Super Administrator
                      </span>
                    ) : user?.role === 'admin' ? (
                      <span className="inline-block mt-1 px-2 py-0.5 bg-blue-100 text-blue-700 text-xs rounded-full">
                        Administrator
                      </span>
                    ) : null}
                  </div>
                  <DropdownMenuSeparator />
                  <DropdownMenuItem asChild>
                    <Link to={createPageUrl('UserProfile')} className="cursor-pointer">
                      <User className="w-4 h-4 mr-2" />
                      Profilul meu
                    </Link>
                  </DropdownMenuItem>
                  <DropdownMenuItem asChild>
                    <Link to={createPageUrl('MyTickets')} className="cursor-pointer">
                      <Ticket className="w-4 h-4 mr-2" />
                      Cererile mele
                    </Link>
                  </DropdownMenuItem>
                  {(user?.is_super_admin || user?.email === 'digitalizare@portal.com') && (
                    <>
                      <DropdownMenuSeparator />
                      <DropdownMenuItem asChild>
                        <Link to={createPageUrl('InterfaceEditor')} className="cursor-pointer">
                          <Paintbrush className="w-4 h-4 mr-2" />
                          Editare Interfata
                        </Link>
                      </DropdownMenuItem>
                    </>
                  )}
                  {isDigitalizareAdmin && (
                    <DropdownMenuItem onClick={() => setShowPasswordDialog(true)} className="cursor-pointer">
                      <Lock className="w-4 h-4 mr-2" />
                      Schimba parola
                    </DropdownMenuItem>
                  )}
                  <ThemeSelector />
                  <DropdownMenuSeparator />
                  <DropdownMenuItem onClick={handleLogout} className="text-red-600 cursor-pointer">
                    <LogOut className="w-4 h-4 mr-2" />
                    Deconectare
                  </DropdownMenuItem>
                </DropdownMenuContent>
              </DropdownMenu>

              {/* Mobile Menu Button — Sheet-ul mobil e deschis de acest buton */}
              <Button
                variant="ghost"
                size="icon"
                aria-label="Deschide meniul"
                className="md:hidden min-h-[44px] min-w-[44px]"
                onClick={() => setIsMobileMenuOpen(true)}
              >
                {isMobileMenuOpen ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
              </Button>
            </div>
          </div>
        </div>

        {/* Mobile Navigation — bottom-sheet nativ (Apple/Google): glisează de
            jos, safe-area inclus; închidere prin scrim/swipe (Radix Dialog). */}
        <Sheet open={isMobileMenuOpen} onOpenChange={setIsMobileMenuOpen}>
          <SheetContent
            side="bottom"
            aria-label="Meniu navigare"
            className="p-0 max-h-[90dvh] overflow-y-auto rounded-t-2xl pb-[max(1rem,env(safe-area-inset-bottom))]"
          >
            <SheetTitle className="sr-only">Meniu navigare</SheetTitle>
            <div className="px-4 pt-3 pb-2">
              {/* grabber vizual (model iOS) */}
              <div className="mx-auto mb-3 h-1.5 w-10 rounded-full bg-slate-300 dark:bg-slate-600" aria-hidden="true" />
              {navItems.map((item) => {
                const Icon = item.icon;
                const isActive = currentPageName === item.name;
                return (
                  <Link
                    key={item.name}
                    to={createPageUrl(item.name)}
                    onClick={() => setIsMobileMenuOpen(false)}
                    className={cn(
                      "flex items-center gap-3 px-4 py-3 rounded-xl text-sm font-medium transition-colors min-h-[48px]",
                      isActive
                        ? "bg-blue-50 text-blue-700 dark:bg-blue-950/40 dark:text-blue-300"
                        : "text-slate-600 dark:text-slate-300 hover:bg-muted"
                    )}
                  >
                    <Icon className="w-5 h-5 shrink-0" />
                    {item.label}
                  </Link>
                );
              })}
              {/* Profil: acțiuni din dropdown, în sheet-ul mobil */}
              <div className="mt-2 border-t pt-2">
                <Link
                  to={createPageUrl('UserProfile')}
                  onClick={() => setIsMobileMenuOpen(false)}
                  className="flex items-center gap-3 px-4 py-3 rounded-xl text-sm font-medium text-slate-600 dark:text-slate-300 hover:bg-muted min-h-[48px]"
                >
                  <User className="w-5 h-5 shrink-0" />
                  Profilul meu
                </Link>
                {isDigitalizareAdmin && (
                  <button
                    type="button"
                    onClick={() => { setIsMobileMenuOpen(false); setShowPasswordDialog(true); }}
                    className="flex w-full items-center gap-3 px-4 py-3 rounded-xl text-sm font-medium text-slate-600 dark:text-slate-300 hover:bg-muted min-h-[48px]"
                  >
                    <Lock className="w-5 h-5 shrink-0" />
                    Schimba parola
                  </button>
                )}
                <button
                  type="button"
                  onClick={handleLogout}
                  className="flex w-full items-center gap-3 px-4 py-3 rounded-xl text-sm font-medium text-red-600 dark:text-red-400 hover:bg-red-50 dark:hover:bg-red-950/30 min-h-[48px]"
                >
                  <LogOut className="w-5 h-5 shrink-0" />
                  Deconectare
                </button>
              </div>
            </div>
          </SheetContent>
        </Sheet>
      </nav>

      {/* Page Content */}
      <main className="flex-1">
        {children}
      </main>

      {/* Dialog Schimbare Parola - doar pentru Digitalizare Admin */}
      {isDigitalizareAdmin && (
        <Dialog open={showPasswordDialog} onOpenChange={setShowPasswordDialog}>
          <DialogContent className="sm:max-w-md">
            <DialogHeader>
              <DialogTitle className="flex items-center gap-2">
                <Lock className="w-5 h-5" />
                Schimbare Parola
              </DialogTitle>
              <DialogDescription>
                Ca Digitalizare Admin, poti schimba parola ta de acces.
              </DialogDescription>
            </DialogHeader>
            <div className="space-y-4 mt-4">
              <div>
                <Label htmlFor="current-password">Parola curenta</Label>
                <div className="relative">
                  <Input
                    id="current-password"
                    type={showPasswordFields.current ? "text" : "password"}
                    value={passwordForm.current}
                    onChange={(e) => setPasswordForm({ ...passwordForm, current: e.target.value })}
                    placeholder="Introdu parola curenta"
                    className="pr-10"
                  />
                  <button
                    type="button"
                    onClick={() => setShowPasswordFields({ ...showPasswordFields, current: !showPasswordFields.current })}
                    aria-label={showPasswordFields.current ? 'Ascunde parola' : 'Afișează parola'}
                    className="absolute right-2 top-1/2 -translate-y-1/2 text-slate-600 hover:text-slate-900 dark:text-slate-300 dark:hover:text-white"
                  >
                    {showPasswordFields.current ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                  </button>
                </div>
              </div>
              <div>
                <Label htmlFor="new-password">Parola noua</Label>
                <div className="relative">
                  <Input
                    id="new-password"
                    type={showPasswordFields.new ? "text" : "password"}
                    value={passwordForm.new}
                    onChange={(e) => setPasswordForm({ ...passwordForm, new: e.target.value })}
                    placeholder="Introdu parola noua (min. 6 caractere)"
                    className="pr-10"
                  />
                  <button
                    type="button"
                    onClick={() => setShowPasswordFields({ ...showPasswordFields, new: !showPasswordFields.new })}
                    aria-label={showPasswordFields.new ? 'Ascunde parola' : 'Afișează parola'}
                    className="absolute right-2 top-1/2 -translate-y-1/2 text-slate-600 hover:text-slate-900 dark:text-slate-300 dark:hover:text-white"
                  >
                    {showPasswordFields.new ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                  </button>
                </div>
              </div>
              <div>
                <Label htmlFor="confirm-password">Confirma parola noua</Label>
                <div className="relative">
                  <Input
                    id="confirm-password"
                    type={showPasswordFields.confirm ? "text" : "password"}
                    value={passwordForm.confirm}
                    onChange={(e) => setPasswordForm({ ...passwordForm, confirm: e.target.value })}
                    placeholder="Confirma parola noua"
                    className="pr-10"
                  />
                  <button
                    type="button"
                    onClick={() => setShowPasswordFields({ ...showPasswordFields, confirm: !showPasswordFields.confirm })}
                    aria-label={showPasswordFields.confirm ? 'Ascunde parola' : 'Afișează parola'}
                    className="absolute right-2 top-1/2 -translate-y-1/2 text-slate-600 hover:text-slate-900 dark:text-slate-300 dark:hover:text-white"
                  >
                    {showPasswordFields.confirm ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                  </button>
                </div>
              </div>
              <div className="flex gap-2 justify-end pt-2">
                <Button
                  onClick={() => {
                    setShowPasswordDialog(false);
                    setPasswordForm({ current: '', new: '', confirm: '' });
                  }}
                  variant="outline"
                  disabled={isChangingPassword}
                >
                  Anuleaza
                </Button>
                <Button
                  onClick={handleChangePassword}
                  disabled={isChangingPassword}
                >
                  {isChangingPassword ? (
                    <>
                      <RefreshCw className="w-4 h-4 mr-2 animate-spin" />
                      Se schimba...
                    </>
                  ) : (
                    <>
                      <Lock className="w-4 h-4 mr-2" />
                      Salveaza parola
                    </>
                  )}
                </Button>
              </div>
            </div>
          </DialogContent>
        </Dialog>
      )}

      {/* Transfer Request Popup - apare global cand un agent primeste cerere de transfer */}
      <Dialog open={showTransferPopup} onOpenChange={(open) => {
        if (!open && !isProcessingTransfer) {
          // Nu permite inchiderea fara decizie - trebuie accept sau refuz
        }
      }}>
        <DialogContent className="sm:max-w-md" onPointerDownOutside={(e) => e.preventDefault()}>
          <DialogHeader>
            <DialogTitle className="flex items-center gap-2 text-orange-700">
              <ArrowRightLeft className="w-5 h-5" />
              Cerere de Transfer
            </DialogTitle>
            <DialogDescription>
              Un coleg doreste sa va transfere un tichet.
            </DialogDescription>
          </DialogHeader>
          
          {pendingTransfer && (
            <div className="space-y-4">
              <div className="bg-orange-50 border border-orange-200 rounded-lg p-4 space-y-2">
                <div>
                  <p className="text-xs text-orange-500 uppercase tracking-wide">Tichet</p>
                  <p className="font-medium text-slate-800">{pendingTransfer.ticket_title}</p>
                </div>
                <div>
                  <p className="text-xs text-orange-500 uppercase tracking-wide">De la</p>
                  <p className="font-medium text-slate-800">{pendingTransfer.from_agent_name}</p>
                </div>
                {pendingTransfer.reason && (
                  <div>
                    <p className="text-xs text-orange-500 uppercase tracking-wide">Motiv</p>
                    <p className="text-sm text-slate-600">{pendingTransfer.reason}</p>
                  </div>
                )}
              </div>
              
              <div className="space-y-2">
                <Label className="text-sm">Motiv refuz (necesar doar la refuz)</Label>
                <Textarea
                  value={transferRefuseReason}
                  onChange={(e) => setTransferRefuseReason(e.target.value)}
                  placeholder="Explicati de ce refuzati transferul..."
                  rows={2}
                />
              </div>
            </div>
          )}
          
          <DialogFooter className="flex gap-2 sm:gap-2">
            <Button 
              variant="destructive"
              onClick={() => handleTransferDecision(false)}
              disabled={isProcessingTransfer || !transferRefuseReason.trim()}
              className="flex-1"
            >
              {isProcessingTransfer ? (
                <Loader2 className="w-4 h-4 animate-spin mr-2" />
              ) : (
                <X className="w-4 h-4 mr-2" />
              )}
              Refuza
            </Button>
            <Button 
              onClick={() => handleTransferDecision(true)}
              disabled={isProcessingTransfer}
              className="flex-1 bg-green-600 hover:bg-green-700"
            >
              {isProcessingTransfer ? (
                <Loader2 className="w-4 h-4 animate-spin mr-2" />
              ) : (
                <Check className="w-4 h-4 mr-2" />
              )}
              Accepta
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}