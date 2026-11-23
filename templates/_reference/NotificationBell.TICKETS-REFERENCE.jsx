import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Button } from "@/components/ui/button";
import { ScrollArea } from "@/components/ui/scroll-area";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { Bell, Check, Ticket, AlertCircle, Clock, ClipboardList } from "lucide-react";
import { cn, formatRoDate } from "@/lib/utils";
import { motion, AnimatePresence } from "framer-motion";

export default function NotificationBell({ notifications = [], onMarkAsRead, onMarkAllAsRead }) {
  const [isOpen, setIsOpen] = useState(false);
  const navigate = useNavigate();
  const unreadCount = notifications.filter(n => !n.is_read).length;

  const getNotificationIcon = (type, notification) => {
    if (notification?.form_id) return ClipboardList;
    switch (type) {
      case 'ticket_update': return Ticket;
      case 'assignment': return Clock;
      case 'sla_warning': return AlertCircle;
      default: return Bell;
    }
  };

  const getNotificationColor = (type, notification) => {
    if (notification?.form_id) return 'bg-indigo-100 text-indigo-600 dark:bg-indigo-500/15 dark:text-indigo-300';
    switch (type) {
      case 'ticket_update': return 'bg-blue-100 text-blue-600 dark:bg-blue-500/15 dark:text-blue-300';
      case 'assignment': return 'bg-purple-100 text-purple-600 dark:bg-purple-500/15 dark:text-purple-300';
      case 'sla_warning': return 'bg-red-100 text-red-600 dark:bg-red-500/15 dark:text-red-300';
      case 'approval_required': return 'bg-amber-100 text-amber-600 dark:bg-amber-500/15 dark:text-amber-300';
      default: return 'bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300';
    }
  };

  return (
    <Popover open={isOpen} onOpenChange={setIsOpen}>
      <PopoverTrigger asChild>
        <Button
          variant="ghost"
          size="icon"
          aria-label={unreadCount > 0 ? `Notificări, ${unreadCount} necitite` : 'Notificări'}
          className="relative min-w-[44px] min-h-[44px] sm:min-w-10 sm:min-h-10"
        >
          <Bell className="w-5 h-5" />
          {unreadCount > 0 && (
            <span className="absolute -top-0.5 -right-0.5 w-5 h-5 bg-red-500 text-white text-xs rounded-full flex items-center justify-center font-medium">
              {unreadCount > 9 ? '9+' : unreadCount}
            </span>
          )}
        </Button>
      </PopoverTrigger>
      <PopoverContent className="w-[calc(100vw-2rem)] sm:w-96 p-0" align="end">
        <div className="p-3 sm:p-4 border-b flex items-center justify-between">
          <h3 className="font-semibold text-slate-900 dark:text-slate-100 text-sm sm:text-base">Notificari</h3>
          {unreadCount > 0 && (
            <Button
              variant="ghost"
              size="sm"
              className="text-[10px] sm:text-xs min-h-[44px] sm:min-h-8"
              onClick={onMarkAllAsRead}
            >
              <Check className="w-3 h-3 mr-1" />
              Marcheaza toate citite
            </Button>
          )}
        </div>

        <ScrollArea className="h-[300px] sm:h-[400px]">
          <AnimatePresence>
            {notifications.length === 0 ? (
              <div className="p-8 text-center">
                <Bell className="w-12 h-12 mx-auto text-slate-200 dark:text-slate-700 mb-3" />
                <p className="text-sm text-slate-500 dark:text-slate-400">Nicio notificare</p>
              </div>
            ) : (
              <div className="divide-y">
                {notifications.map((notification) => {
                  const Icon = getNotificationIcon(notification.type, notification);
                  return (
                    <motion.div
                      key={notification.id}
                      initial={{ opacity: 0, y: -10 }}
                      animate={{ opacity: 1, y: 0 }}
                      exit={{ opacity: 0, x: -10 }}
                      role="button"
                      tabIndex={0}
                      onKeyDown={(e) => {
                        if (e.key === 'Enter' || e.key === ' ') {
                          e.preventDefault();
                          e.currentTarget.click();
                        }
                      }}
                      className={cn(
                        "p-3 sm:p-4 hover:bg-slate-50 dark:hover:bg-slate-800/60 transition-colors cursor-pointer",
                        !notification.is_read && "bg-blue-50/50 dark:bg-blue-500/10"
                      )}
                      onClick={() => {
                        // Mark as read
                        onMarkAsRead?.(notification.id);
                        
                        // Navigate to form if it's a form-related notification
                        if (notification.form_id && notification.application_id) {
                          setIsOpen(false);
                          navigate(`/AppWorkspace?appId=${notification.application_id}&tab=forms&formId=${notification.form_id}`);
                        }
                        // Navigate to ticket if it's a ticket-related notification
                        else if (notification.ticket_id) {
                          setIsOpen(false);
                          navigate(`/TicketDetails?ticketId=${notification.ticket_id}`);
                        }
                      }}
                    >
                      <div className="flex gap-2 sm:gap-3">
                        <div className={cn(
                          "w-9 h-9 sm:w-10 sm:h-10 rounded-full flex items-center justify-center flex-shrink-0",
                          getNotificationColor(notification.type, notification)
                        )}>
                          <Icon className="w-4 h-4 sm:w-5 sm:h-5" />
                        </div>
                        <div className="flex-1 min-w-0">
                          <p className={cn(
                            "text-xs sm:text-sm",
                            !notification.is_read ? "font-medium text-slate-900 dark:text-slate-100" : "text-slate-700 dark:text-slate-300"
                          )}>
                            {notification.title}
                          </p>
                          <p className="text-[10px] sm:text-xs text-slate-500 dark:text-slate-400 mt-0.5 sm:mt-1 line-clamp-2">
                            {notification.message}
                          </p>
                          <p className="text-[10px] sm:text-xs text-slate-400 dark:text-slate-500 mt-1 sm:mt-2">
                            {formatRoDate(notification.created_date, 'dd MMM, HH:mm')}
                          </p>
                        </div>
                        {!notification.is_read && (
                          <div className="w-2 h-2 bg-blue-500 rounded-full flex-shrink-0 mt-2" />
                        )}
                      </div>
                    </motion.div>
                  );
                })}
              </div>
            )}
          </AnimatePresence>
        </ScrollArea>
      </PopoverContent>
    </Popover>
  );
}