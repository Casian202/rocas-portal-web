import { cn } from "@/lib/utils";

/**
 * EmptyState — stare de gol/error partajată (icon + titlu + descriere + acțiune opțională).
 * Înlocuiește <p>-urile muted unare cu un limbaj vizual consistent (pattern MyTickets).
 * Folosește exclusiv token-uri semantice — corect în orice temă (dark inclusiv).
 */
export function EmptyState({ icon: Icon, title, description, action, className }) {
  return (
    <div className={cn("grid place-items-center py-16 text-center space-y-3", className)}>
      {Icon && (
        <div className="w-14 h-14 rounded-full bg-muted flex items-center justify-center">
          <Icon className="w-7 h-7 text-muted-foreground" aria-hidden="true" />
        </div>
      )}
      <div className="space-y-1">
        {title && (
          <h3 className="text-sm font-semibold text-foreground">{title}</h3>
        )}
        {description && (
          <p className="text-sm text-muted-foreground max-w-sm">{description}</p>
        )}
      </div>
      {action}
    </div>
  );
}

export default EmptyState;