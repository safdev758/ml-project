import { useEffect, useState } from 'react';
import { Routes, Route, NavLink as RouterLink, useLocation, Navigate } from 'react-router-dom';
import { AppShell, Badge, Box, Burger, Group, NavLink, Stack, Text, UnstyledButton } from '@mantine/core';
import { useDisclosure } from '@mantine/hooks';
import { api, storage, store } from './api';
import { Contours, Logo } from './components';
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
    <AppShell navbar={{ width: 260, breakpoint: 'sm', collapsed: { mobile: !opened } }} header={{ height: { base: 56, sm: 0 } }} padding={0}>
      <AppShell.Header hiddenFrom="sm" bg="cedar.9" withBorder={false}>
        <Group h="100%" px="md"><Burger opened={opened} onClick={toggle} color="#F3F7F1" size="sm" aria-label="Open menu" /><Logo /></Group>
      </AppShell.Header>
      <AppShell.Navbar bg="cedar.9" p="md" withBorder={false} style={{ overflow: 'hidden' }}>
        <Contours />
        <Stack gap={32} h="100%" style={{ position: 'relative' }}>
          <Box visibleFrom="sm" px={8} pt={12}><Logo /></Box>
          <Stack gap={4}>
            {links.map(([to, label, badge]) => (
              <NavLink key={to} component={RouterLink} to={to} end={to === '/'} label={label} className="nav-link"
                active={to === '/' ? loc.pathname === '/' : loc.pathname.startsWith(to)}
                rightSection={badge ? <Badge color="resin.4" c="#2B1E05" size="md" radius="xl">{badge}</Badge> : null} />
            ))}
          </Stack>
          <Box mt="auto" p="md" style={{ border: '1px solid #2C5A45', borderRadius: 10 }}>
            <Text size="sm" c="#9FBBA8">Suggestions come from</Text>
            <Text ff="heading" fw={600} size="lg" c="#F3F7F1">Policy v{today?.active_policy?.version ?? '…'}</Text>
            <Text size="sm" c="#9FBBA8">{today?.last_session ? `Last session: ${today.last_session.status}` : 'No session yet'}</Text>
          </Box>
          <UnstyledButton onClick={() => { store('sucedre.doctor', null); setDoctor(null); }} c="#9FBBA8" fz="sm" px={8}>
            Sign out {doctor.name}
          </UnstyledButton>
        </Stack>
      </AppShell.Navbar>
      <AppShell.Main>
        <Box p={{ base: 'md', sm: 40 }} pt={{ base: 'md', sm: 32 }} maw={1400}>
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
        </Box>
      </AppShell.Main>
    </AppShell>
  );
}
