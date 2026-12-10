import { useEffect, useState } from 'react';
import { Routes, Route, NavLink as RouterLink, useLocation, Navigate } from 'react-router-dom';
import { Burger, MantineProvider } from '@mantine/core';
import { useDisclosure } from '@mantine/hooks';
import { api, storage, store } from './api';
import { Logo } from './components';
import { workspaceTheme } from './theme';
import Login from './pages/Login';
import Today from './pages/Today';
import Patients from './pages/Patients';
import PatientDetail from './pages/PatientDetail';
import NewVisit from './pages/NewVisit';
import Reviews from './pages/Reviews';
import Learning from './pages/Learning';
import Settings from './pages/Settings';

export default function App() {
  const [doctor, setDoctor] = useState(() => storage('sucedre.doctor', null));
  const [opened, { toggle, close }] = useDisclosure();
  const [today, setToday] = useState(null);
  const loc = useLocation();

  const refresh = () => api.get('/api/today').then(setToday).catch(() => {});
  useEffect(() => { if (doctor) refresh(); }, [doctor, loc.pathname]);
  useEffect(close, [loc.pathname]);

  if (!doctor) return <Login onLogin={(d) => { store('sucedre.doctor', d); setDoctor(d); }} />;

  const links = [
    ['/', 'Today'],
    ['/patients', 'Patients'],
    ['/visit/new', 'New visit'],
    ['/reviews', 'Reviews', today?.waiting],
    ['/learning', 'Learning'],
    ['/settings', 'Settings'],
  ];

  return (
    <MantineProvider theme={workspaceTheme}>
      <div className="workspace">
        <header className="workspace-header">
          <div className="workspace-masthead">
            <div className="workspace-width masthead-inner">
              <div className="masthead-brand">
                <Burger className="mobile-menu-toggle" opened={opened} onClick={toggle} size="sm" color="white"
                  aria-label={opened ? 'Close navigation' : 'Open navigation'} aria-expanded={opened} aria-controls="workspace-navigation" />
                <Logo />
              </div>
              <div className="workspace-account">
                <span className="account-name" title={doctor.name}>{doctor.name}</span>
                <button className="sign-out" onClick={() => { store('sucedre.doctor', null); setDoctor(null); }}>Sign out</button>
              </div>
            </div>
          </div>
          <div className="workspace-navigation" id="workspace-navigation" data-open={opened}>
            <div className="workspace-width navigation-inner">
              <nav aria-label="Main navigation">
                {links.map(([to, label, badge]) => (
                  <RouterLink key={to} to={to} end={to === '/'} className="workspace-link" onClick={close}>
                    {label}
                    {!!badge && <span className="navigation-count">{badge}</span>}
                  </RouterLink>
                ))}
              </nav>
              <div className="policy-status">
                <span>Policy {today?.active_policy ? `v${today.active_policy.version}` : '?'}</span>
                <span>{today?.last_session ? `Last session: ${today.last_session.status}` : 'No session yet'}</span>
              </div>
            </div>
          </div>
        </header>
        <main className="workspace-width workspace-main">
          <Routes>
            <Route path="/" element={<Today today={today} />} />
            <Route path="/patients" element={<Patients doctor={doctor} />} />
            <Route path="/patients/:id" element={<PatientDetail />} />
            <Route path="/visit/new" element={<NewVisit doctor={doctor} onSaved={refresh} />} />
            <Route path="/reviews" element={<Reviews doctor={doctor} today={today} onChange={refresh} />} />
            <Route path="/learning" element={<Learning onChange={refresh} />} />
            <Route path="/settings" element={<Settings doctor={doctor} />} />
            <Route path="*" element={<Navigate to="/" />} />
          </Routes>
        </main>
      </div>
    </MantineProvider>
  );
}
