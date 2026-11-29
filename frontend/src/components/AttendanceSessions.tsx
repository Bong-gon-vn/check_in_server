import { useEffect, useState, type FormEvent } from 'react';
import { CalendarDays, ChevronRight, Download, Plus, Search, Trash2 } from 'lucide-react';
import { downloadCsv, fmtTime, request, type AttendanceSession, type RosterEntry } from '../api';
import { Dialog, useConfirmation } from './Dialogs';

const states = { open: 'Open', scheduled: 'Scheduled', closed: 'Closed', ended: 'Ended' };
const marks = { present: 'Present', late: 'Late', pending: 'Not yet marked', absent: 'Absent' };
type Roster = { session: AttendanceSession; students: RosterEntry[] };
type SessionDraft = {
  title: string;
  starts_at: string;
  ends_at: string;
  early_checkin_minutes: number;
  late_after_minutes: number;
};

function sessionTime(value: Date) {
  return new Date(value.getTime() + 7 * 60 * 60_000).toISOString().slice(0, 16);
}

function newSessionDraft(): SessionDraft {
  const now = Date.now();
  return {
    title: '',
    starts_at: sessionTime(new Date(now)),
    ends_at: sessionTime(new Date(now + 3_600_000)),
    early_checkin_minutes: 15,
    late_after_minutes: 10,
  };
}

const when = new Intl.DateTimeFormat('en-GB', {
  timeZone: 'Asia/Ho_Chi_Minh', day: '2-digit', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit',
});

interface Props {
  token: string;
  sessions: AttendanceSession[];
  refresh: () => Promise<void>;
  logout: () => void;
}

export function AttendanceSessions({ token, sessions, refresh, logout }: Props) {
  const [chosenId, setChosenId] = useState<number | null>(null);
  const selected = sessions.find(item => item.id === chosenId) ?? sessions.find(item => item.state === 'open')
    ?? [...sessions].reverse().find(item => item.state === 'scheduled') ?? sessions[0];
  const [roster, setRoster] = useState<Roster | null>(null);
  const [loadError, setLoadError] = useState('');
  const [actionError, setActionError] = useState('');
  const [draft, setDraft] = useState<SessionDraft | null>(null);
  const [saving, setSaving] = useState(false);
  const [search, setSearch] = useState('');
  const [filter, setFilter] = useState<RosterEntry['status'] | null>(null);
  const { ask, confirmation } = useConfirmation();
  const id = selected?.id;

  useEffect(() => {
    if (!id) {
      setRoster(null);
      return;
    }
    const controller = new AbortController();
    setLoadError('');
    request<Roster>(`/api/v1/sessions/${id}/roster`, token, { signal: controller.signal })
      .then(data => { if (!controller.signal.aborted) setRoster(data); })
      .catch((error: Error & { status?: number }) => {
        if (controller.signal.aborted) return;
        if (error.status === 401) logout();
        else setLoadError(error.message);
      });
    return () => controller.abort();
  }, [id, sessions, token, logout]);

  const detail = roster?.session.id === id ? roster : null;
  const entries = detail?.students ?? [];
  const current = detail?.session ?? selected;
  const term = search.trim().toLowerCase();
  const visible = entries.filter(row => (!filter || row.status === filter) &&
    [row.full_name, row.student_code, row.class_name].some(value => value.toLowerCase().includes(term)));
  const counts = { present: 0, late: 0, pending: 0, absent: 0 };
  for (const row of entries) counts[row.status]++;

  function select(nextId: number) {
    setChosenId(nextId);
    setFilter(null);
    setSearch('');
    setActionError('');
  }

  function reportError(caught: unknown) {
    const error = caught as Error & { status?: number };
    if (error.status === 401) logout();
    else setActionError(error.message);
  }

  async function create(event: FormEvent) {
    event.preventDefault();
    if (!draft || saving) return;
    setActionError('');
    if (!draft.title.trim()) { setActionError('Enter a session name.'); return; }
    if (draft.ends_at <= draft.starts_at) { setActionError('End time must be after start time.'); return; }
    if (draft.ends_at <= sessionTime(new Date())) { setActionError('Choose an end time in the future.'); return; }
    if (!Number.isInteger(draft.early_checkin_minutes) || draft.early_checkin_minutes < 0 || draft.early_checkin_minutes > 240) {
      setActionError('Early check-in must be between 0 and 240 minutes.'); return;
    }
    if (!Number.isInteger(draft.late_after_minutes) || draft.late_after_minutes < 0 || draft.late_after_minutes > 240) {
      setActionError('Late threshold must be between 0 and 240 minutes.'); return;
    }
    setSaving(true);
    try {
      const reply = await request<{ id: number }>('/api/v1/sessions?exclusive=true', token, {
        method: 'POST',
        body: JSON.stringify({ ...draft, title: draft.title.trim(), is_active: true }),
      });
      setChosenId(reply.id);
      setDraft(null);
      await refresh();
    } catch (error) { reportError(error); }
    finally { setSaving(false); }
  }

  async function changeActive(session: AttendanceSession) {
    const activate = !session.is_active;
    if (!activate && !await ask({
      title: <>Close <strong>{session.title}</strong>?</>,
      label: 'Close session',
      danger: true,
      description: 'Check-ins will stop. Students still unmarked will appear as absent.',
    })) return;
    setSaving(true);
    setActionError('');
    try {
      await request(`/api/v1/sessions/${session.id}?exclusive=true`, token, {
        method: 'PATCH', body: JSON.stringify({ is_active: activate }),
      });
      await refresh();
    } catch (error) { reportError(error); }
    finally { setSaving(false); }
  }

  async function deleteSession(session: AttendanceSession) {
    if (!await ask({
      title: <>Delete <strong>{session.title}</strong>?</>,
      label: 'Delete session',
      danger: true,
      description: 'This permanently deletes the session, its roster, and attendance records. Scan History events are retained but detached from this session.',
    })) return;
    setSaving(true);
    setActionError('');
    try {
      await request(`/api/v1/sessions/${session.id}`, token, { method: 'DELETE' });
      setChosenId(null);
      setRoster(null);
      setFilter(null);
      setSearch('');
      await refresh();
    } catch (error) { reportError(error); }
    finally { setSaving(false); }
  }

  function exportRoster() {
    if (!detail) return;
    downloadCsv('attendance-session-' + detail.session.id + '.csv', [
      ['Session', 'Student ID', 'Full name', 'Class', 'Status', 'Check-in (UTC+7)'],
      ...entries.map(row => [detail.session.title, row.student_code, row.full_name, row.class_name,
        marks[row.status], row.marked_at ? fmtTime(row.marked_at, true) : '']),
    ]);
  }

  return (
    <div className="a-sessions">
      <section className="a-panel a-session-list">
        <div className="a-panel-head">
          <h3>Sessions</h3>
          <button className="a-button a-button--dark" onClick={() => { setActionError(''); setDraft(newSessionDraft()); }}>
            <Plus size={15} /> New session
          </button>
        </div>
        {sessions.length === 0 ? <p className="a-session-empty">Create a session to start taking attendance.</p> :
          <div className="a-session-items" aria-label="Attendance sessions">{sessions.map(session => (
            <button key={session.id} className={'a-session-item' + (session.id === id ? ' is-selected' : '')}
              aria-current={session.id === id ? 'true' : undefined} onClick={() => select(session.id)}>
              <span className="a-session-item-copy">
                <span className={'a-session-state ' + session.state}>{states[session.state]}</span>
                <strong>{session.title}</strong>
                <small>{when.format(new Date(session.starts_at))}</small>
                <small>Early {session.early_checkin_minutes}m · Late after {session.late_after_minutes}m</small>
              </span>
              <ChevronRight size={16} aria-hidden="true" />
            </button>
          ))}</div>}
      </section>

      <section className="a-panel a-roster-panel" aria-label="Session attendance">
        {current ? <>
          <div className="a-panel-head a-roster-head">
            <div>
              <h3>{current.title}</h3>
              <p><CalendarDays size={15} /> {when.format(new Date(current.starts_at))} – {when.format(new Date(current.ends_at))} (UTC+7)</p>
              <p className="a-session-policy-summary">Early check-in: {current.early_checkin_minutes} min before start · Late after: {current.late_after_minutes} min</p>
            </div>
            <div className="a-roster-actions">
              {current.state !== 'ended' && <button type="button" className="a-button a-button--outline" disabled={saving}
                onClick={() => void changeActive(current)}>{current.is_active ? 'Close session' : 'Reopen session'}</button>}
              <button type="button" className="a-button a-button--outline" disabled={!detail || !entries.length}
                onClick={exportRoster}><Download size={15} /> Export CSV</button>
              <button type="button" className="a-danger-button" disabled={saving}
                onClick={() => void deleteSession(current)}><Trash2 size={15} /> Delete</button>
            </div>
          </div>
          {actionError && !draft && <p className="a-session-error" role="alert">{actionError}</p>}
          {loadError && <p className="a-session-error" role="alert">{loadError} <button onClick={() => void refresh()}>Retry</button></p>}
          {detail ? <>
            <div className="a-roster-counts" aria-label="Filter attendance by status">
              {(Object.keys(marks) as Array<keyof typeof marks>).map(key => (
                <button key={key} className={'a-roster-count ' + key} aria-pressed={filter === key}
                  onClick={() => setFilter(filter === key ? null : key)}><strong>{counts[key]}</strong><span>{marks[key]}</span></button>
              ))}
            </div>
            <div className="a-toolbar">
              <div className="a-search"><Search size={16} /><input value={search} onChange={e => setSearch(e.target.value)}
                aria-label="Search roster" placeholder="Search name, student ID, or class" /></div>
              <span>{visible.length} of {entries.length} students</span>
            </div>
            <div className="a-tablewrap"><table className="a-table a-roster-table">
              <thead><tr><th>Student</th><th>Student ID</th><th>Class</th><th>Status</th><th>Check-in</th></tr></thead>
              <tbody>{visible.map(row => <tr key={row.student_id}><td><strong>{row.full_name}</strong></td>
                <td>{row.student_code}</td><td>{row.class_name}</td><td><span className={'a-roster-mark ' + row.status}>{marks[row.status]}</span></td>
                <td>{row.marked_at ? fmtTime(row.marked_at) : '—'}</td></tr>)}</tbody>
            </table></div>
            {!visible.length && <p className="a-session-empty">{entries.length ? 'No students match this filter.' : 'This roster is empty.'}</p>}
          </> : !loadError && <p className="a-session-empty" role="status">Loading roster…</p>}
        </> : <div className="a-roster-placeholder"><CalendarDays size={30} /><h3>Session roster</h3>
          <p>Select a session to view its attendance.</p></div>}
      </section>

      {draft && <Dialog title="New attendance session" description="Session times use Vietnam time (UTC+7)."
        onDismiss={() => { if (!saving) { setDraft(null); setActionError(''); } }}>
        <form className="a-form a-session-form" onSubmit={create}>
          <label>Session name<input required autoFocus maxLength={160} placeholder="e.g. Embedded Systems · Lab 2"
            value={draft.title} onChange={e => setDraft({ ...draft, title: e.target.value })} /></label>
          <div className="a-session-dates">
            <label>Start time<input type="datetime-local" required value={draft.starts_at}
              onChange={e => setDraft({ ...draft, starts_at: e.target.value })} /></label>
            <label>End time<input type="datetime-local" required value={draft.ends_at}
              onChange={e => setDraft({ ...draft, ends_at: e.target.value })} /></label>
          </div>
          <div className="a-session-policy-grid">
            <label>Early check-in (minutes before start)
              <input type="number" min={0} max={240} step={1} required value={draft.early_checkin_minutes}
                onChange={e => setDraft({ ...draft, early_checkin_minutes: Number(e.target.value) })} />
            </label>
            <label>Mark as late after (minutes)
              <input type="number" min={0} max={240} step={1} required value={draft.late_after_minutes}
                onChange={e => setDraft({ ...draft, late_after_minutes: Number(e.target.value) })} />
            </label>
          </div>
          <p className="a-form-help">The roster starts with all active students. Check-in opens before the start time. Arrivals within the late threshold are Present; later arrivals are Late. Defaults: 15 minutes early and 10 minutes late.</p>
          {actionError && <p className="a-session-error" role="alert">{actionError}</p>}
          <div className="a-dialog-actions">
            <button type="button" className="a-button a-button--outline" disabled={saving}
              onClick={() => { setDraft(null); setActionError(''); }}>Cancel</button>
            <button className="a-button a-button--dark" disabled={saving}>{saving ? 'Creating…' : 'Create session'}</button>
          </div>
        </form>
      </Dialog>}
      {confirmation}
    </div>
  );
}
