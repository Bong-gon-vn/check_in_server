import { useCallback, useEffect, useId, useRef, useState, type ReactNode } from 'react';
import { ShieldCheck, AlertCircle } from 'lucide-react';

interface DialogProps {
  title: ReactNode;
  children: ReactNode;
  onDismiss: () => void;
  className?: string;
  icon?: ReactNode;
  description?: string;
}

export function Dialog({ title, children, onDismiss, className = '', icon, description }: DialogProps) {
  const element = useRef<HTMLDialogElement>(null);
  const titleId = useId();
  const descriptionId = useId();
  useEffect(() => {
    const dialog = element.current!;
    const trigger = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    dialog.showModal();
    return () => {
      dialog.close();
      if (trigger?.isConnected) trigger.focus({ preventScroll: true });
    };
  }, []);
  return (
    <dialog ref={element} className={'a-dialog ' + className} aria-labelledby={titleId}
      aria-describedby={description ? descriptionId : undefined}
      onCancel={(event) => { event.preventDefault(); onDismiss(); }}>
      {icon && <div className="a-dialog-icon" aria-hidden="true">{icon}</div>}
      <h2 id={titleId}>{title}</h2>
      {description && <p id={descriptionId}>{description}</p>}
      {children}
    </dialog>
  );
}

interface ConfirmOptions {
  title: ReactNode;
  description?: string;
  label: string;
  danger?: boolean;
}

export function useConfirmation() {
  const [options, setOptions] = useState<ConfirmOptions | null>(null);
  const answer = useRef<((accepted: boolean) => void) | null>(null);
  const ask = useCallback((next: ConfirmOptions) => {
    if (answer.current) return Promise.resolve(false);
    return new Promise<boolean>((resolve) => {
      answer.current = resolve;
      setOptions(next);
    });
  }, []);
  const finish = useCallback((accepted: boolean) => {
    const resolve = answer.current;
    answer.current = null;
    setOptions(null);
    resolve?.(accepted);
  }, []);
  const dismiss = useCallback(() => finish(false), [finish]);
  useEffect(() => () => {
    answer.current?.(false);
    answer.current = null;
  }, []);
  const confirmation = options && (
    <Dialog title={options.title} description={options.description} onDismiss={() => finish(false)}
      className={options.danger ? 'a-confirm a-confirm-danger' : 'a-confirm'}
      icon={options.danger ? <AlertCircle size={23} /> : <ShieldCheck size={23} />}>
      <div className="a-dialog-actions">
        <button type="button" autoFocus className="a-button a-button--outline" onClick={() => finish(false)}>Cancel</button>
        <button type="button" className={options.danger ? 'a-danger-button' : 'a-button a-button--dark'}
          onClick={() => finish(true)}>{options.label}</button>
      </div>
    </Dialog>
  );
  return { ask, confirmation, dismiss };
}
