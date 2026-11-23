import { useCallback, useEffect, useState } from "react";
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "./alert-dialog";

/**
 * ConfirmHost — confirmare distructivă partajată (înlocuiește window.confirm nativ,
 * care blochează thread-ul și nu are focus management/keyboard handling).
 *
 * Folosire (o singură montare în App.jsx):
 *   const confirm = useConfirm();
 *   if (!(await confirm({ title: 'Ștergi aplicația?', description: name }))) return;
 *
 * Opțiuni: title, description, confirmText, cancelText, danger (default true → stil destructive).
 */
let openDialog = null;
let nextId = 0;

export function useConfirm() {
  return useCallback((options) => {
    if (!openDialog) {
      // Fallback transparent dacă hostul nu e montat (nu trebuie să rupă fluxul)
      return Promise.resolve(window.confirm(options?.description || options?.title || 'Confirmă acțiunea'));
    }
    return new Promise((resolve) => {
      openDialog({ ...options, id: ++nextId, resolve });
    });
  }, []);
}

export function ConfirmHost() {
  const [req, setReq] = useState(null);

  useEffect(() => {
    openDialog = (r) => setReq(r);
    return () => { openDialog = null; };
  }, []);

  const settle = (answer) => {
    try { req?.resolve(answer); } catch { /* promisiune deja rezolvată */ }
    setReq(null);
  };

  const handleOpenChange = (isOpen) => {
    if (!isOpen) settle(false);
  };

  return (
    <AlertDialog open={!!req} onOpenChange={handleOpenChange}>
      {req && (
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>{req.title || 'Confirmă acțiunea'}</AlertDialogTitle>
            {req.description && (
              <AlertDialogDescription>{req.description}</AlertDialogDescription>
            )}
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel onClick={() => settle(false)}>
              {req.cancelText || 'Anulează'}
            </AlertDialogCancel>
            <AlertDialogAction
              onClick={() => settle(true)}
              className={req.danger !== false
                ? "bg-destructive text-destructive-foreground hover:bg-destructive/90"
                : undefined}
            >
              {req.confirmText || 'Confirmă'}
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      )}
    </AlertDialog>
  );
}

export default ConfirmHost;