import React, {useEffect, useId, useRef} from 'react';

export function SalesDialog({title, onClose, children}) {
  const ref = useRef(null), titleId = useId();
  useEffect(() => {
    const previous = document.activeElement;
    const dialog = ref.current;
    if (dialog.showModal) dialog.showModal();
    else dialog.setAttribute('open', '');
    return () => { if (previous?.isConnected) previous.focus(); };
  }, []);
  return <dialog ref={ref} className="sales-dialog" aria-labelledby={titleId}
    onCancel={event => {event.preventDefault(); onClose();}}>
    <header className="sales-dialog__head"><h2 id={titleId}>{title}</h2>
      <button type="button" className="btn btn--quiet" onClick={onClose} aria-label="Schließen">Schließen</button></header>
    <div className="sales-dialog__body">{children}</div>
  </dialog>;
}
