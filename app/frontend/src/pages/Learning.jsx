import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Badge, Button, Card, Code, Group, Modal, ScrollArea, SimpleGrid, Stack, Switch, Table, Text, Title } from '@mantine/core';
import { LineChart } from '@mantine/charts';
import { notifications } from '@mantine/notifications';
import { api, fmtTime } from '../api';
import { PageHeader, SessionBadge } from '../components';

const f2 = (x) => (x == null || Number.isNaN(x) ? '–' : Number(x).toFixed(2));
const params = (p) => Object.entries(p || {}).map(([k, v]) => `${k === 'lam' ? 'λ' : k === 'alpha' ? 'α' : k === 'eps' ? 'ε' : k} ${v}`).join(', ');
const FAMILY = { linucb: 'LinUCB', thompson: 'Thompson', eps_greedy: 'ε-greedy' };

export default function Learning({ onChange }) {
  const [sessions, setSessions] = useState([]);
  const [policies, setPolicies] = useState([]);
  const [detail, setDetail] = useState(null);
  const [showHidden, setShowHidden] = useState(false);
  const [running, setRunning] = useState(false);
  const [log, setLog] = useState(null);

  const load = async () => {
    const [s, p] = await Promise.all([api.get('/api/sessions'), api.get('/api/policies')]);
    setSessions(s);
    setPolicies(p);
    const withCands = s.find((x) => x.status === 'promoted' || x.status === 'kept');
    setDetail(withCands ? await api.get(`/api/sessions/${withCands.id}`) : null);
  };
  useEffect(() => { load(); }, []);

  const runNow = async () => {
    setRunning(true);
    try {
      await api.post('/api/sessions/run-now');
      await load();
      onChange?.();
      notifications.show({ color: 'cedar.8', title: 'Session finished', message: 'See the result in the history below.' });
    } finally { setRunning(false); }
  };
  const activate = async (p) => { await api.post(`/api/policies/${p.id}/activate`); load(); onChange?.(); };
  const hidePolicy = async (p, hidden) => { await api.patch(`/api/policies/${p.id}`, { hidden }); load(); };
  const hideSession = async (s, hidden) => { await api.patch(`/api/sessions/${s.id}`, { hidden }); load(); };

  const last = sessions[0];
  const chart = [...policies].filter((p) => p.dr != null).reverse().map((p) => ({ version: `v${p.version}`, DR: p.dr, 'Lower bound': p.dr_low, 'Upper bound': p.dr_high }));
  const visiblePolicies = policies.filter((p) => showHidden || !p.hidden);
  const visibleSessions = sessions.filter((s) => showHidden || !s.hidden);

  return (
    <>
      <PageHeader title="Learning" sub="On schedule, the app retrains on the doctors' marks. A new policy replaces the active one only if offline evaluation says it's better."
        right={<Group><Button component={Link} to="/settings?tab=schedule" variant="default" size="md">Change schedule</Button><Button size="md" loading={running} onClick={runNow}>Run session now</Button></Group>} />

      <SimpleGrid cols={{ base: 1, lg: 2 }} spacing="lg" mb="lg">
        <Card className="surface">
          <Group justify="space-between" mb="md"><Title order={3} fz={20}>Last session</Title>{last && <SessionBadge status={last.status} />}</Group>
          {last ? (
            <Stack gap={10}>
              <Text>{fmtTime(last.started_at)}, {last.trigger === 'manual' ? 'run by hand' : 'scheduled'}</Text>
              <Text c="dimmed">{last.reason}</Text>
              <Group gap="xl"><Stack gap={0}><Text size="sm" c="dimmed">New marks</Text><Text fw={700} className="num">{last.n_new}</Text></Stack>
                <Stack gap={0}><Text size="sm" c="dimmed">Marked visits used</Text><Text fw={700} className="num">{last.n_logs}</Text></Stack>
                <Stack gap={0}><Text size="sm" c="dimmed">Promoted</Text><Text fw={700}>{last.promoted_version ? `v${last.promoted_version}` : 'no'}</Text></Stack></Group>
              <Button variant="subtle" color="stream.7" w="fit-content" px={0} onClick={() => setLog(last)}>Open log</Button>
            </Stack>
          ) : <Text c="dimmed">No session yet. It runs on schedule, or press Run session now.</Text>}
        </Card>
        <Card className="surface">
          <Title order={3} fz={20}>Doubly Robust estimate per version</Title>
          <Text size="sm" c="dimmed" mb="md">Share of suggestions doctors would mark correct, with 95% interval</Text>
          {chart.length ? (
            <LineChart h={220} data={chart} dataKey="version" yAxisProps={{ domain: [0, 1] }} curveType="linear"
              series={[{ name: 'DR', color: 'cedar.8' }, { name: 'Lower bound', color: 'fern.4', strokeDasharray: '5 5' }, { name: 'Upper bound', color: 'fern.4', strokeDasharray: '5 5' }]} />
          ) : <Text c="dimmed">Versions get a score once a session has evaluated them on real marks.</Text>}
        </Card>
      </SimpleGrid>

      {detail?.candidates?.length > 0 && (
        <Card className="surface" mb="lg" p={0}>
          <Group justify="space-between" p="lg" pb="sm"><Title order={3} fz={20}>Candidates from the last evaluated session</Title><Text size="sm" c="dimmed">Top 6 of {detail.candidates.length}, by DR</Text></Group>
          <Table.ScrollContainer minWidth={760}>
            <Table horizontalSpacing="lg" verticalSpacing="sm">
              <Table.Thead><Table.Tr><Table.Th>Policy</Table.Th><Table.Th>Settings</Table.Th><Table.Th ta="right">IPS</Table.Th><Table.Th ta="right">SNIPS</Table.Th><Table.Th ta="right">DR</Table.Th><Table.Th>DR 95% interval</Table.Th></Table.Tr></Table.Thead>
              <Table.Tbody>
                {detail.candidates.slice(0, 6).map((c, i) => (
                  <Table.Tr key={i} bg={i === 0 ? '#EEF5E6' : undefined}>
                    <Table.Td fw={700}>{FAMILY[c.family] || c.family}</Table.Td><Table.Td>{params(Object.fromEntries(Object.entries(c).filter(([k]) => ['eps', 'alpha', 'v', 'lam'].includes(k))))}</Table.Td>
                    <Table.Td ta="right" className="num">{f2(c.ips)}</Table.Td><Table.Td ta="right" className="num">{f2(c.snips)}</Table.Td>
                    <Table.Td ta="right" className="num" fw={i === 0 ? 700 : 400}>{f2(c.dr)}</Table.Td><Table.Td className="num">{f2(c.dr_low)} to {f2(c.dr_high)}</Table.Td>
                  </Table.Tr>
                ))}
              </Table.Tbody>
            </Table>
          </Table.ScrollContainer>
        </Card>
      )}

      <Group justify="flex-end" mb="sm"><Switch label="Show hidden versions and sessions" checked={showHidden} onChange={(e) => setShowHidden(e.currentTarget.checked)} /></Group>
      <SimpleGrid cols={{ base: 1, xl: 2 }} spacing="lg">
        <Card className="surface" p={0}>
          <Title order={3} fz={20} p="lg" pb="sm">Policy versions</Title>
          <Table.ScrollContainer minWidth={560}>
            <Table horizontalSpacing="lg" verticalSpacing="sm">
              <Table.Thead><Table.Tr><Table.Th>Version</Table.Th><Table.Th>Policy</Table.Th><Table.Th ta="right">DR</Table.Th><Table.Th>Created</Table.Th><Table.Th /></Table.Tr></Table.Thead>
              <Table.Tbody>
                {visiblePolicies.map((p) => (
                  <Table.Tr key={p.id} opacity={p.hidden ? 0.55 : 1}>
                    <Table.Td fw={700}>v{p.version}</Table.Td>
                    <Table.Td><Text size="sm">{FAMILY[p.family] || p.family}, {params(p.params)}</Text><Text size="xs" c="dimmed">{p.note}</Text></Table.Td>
                    <Table.Td ta="right" className="num">{f2(p.dr)}</Table.Td>
                    <Table.Td>{fmtTime(p.created_at)}</Table.Td>
                    <Table.Td ta="right">{p.status === 'active' ? <Badge color="cedar.8">Active</Badge> : (
                      <Group gap={4} justify="flex-end" wrap="nowrap"><Button size="compact-sm" variant="default" onClick={() => activate(p)}>Make active</Button>
                        <Button size="compact-sm" variant="subtle" color="gray" onClick={() => hidePolicy(p, !p.hidden)}>{p.hidden ? 'Show' : 'Hide'}</Button></Group>)}</Table.Td>
                  </Table.Tr>
                ))}
              </Table.Tbody>
            </Table>
          </Table.ScrollContainer>
        </Card>
        <Card className="surface" p={0}>
          <Title order={3} fz={20} p="lg" pb="sm">Session history</Title>
          <Table.ScrollContainer minWidth={560}>
            <Table horizontalSpacing="lg" verticalSpacing="sm">
              <Table.Thead><Table.Tr><Table.Th>Started</Table.Th><Table.Th ta="right">New marks</Table.Th><Table.Th>Outcome</Table.Th><Table.Th /></Table.Tr></Table.Thead>
              <Table.Tbody>
                {visibleSessions.map((s) => (
                  <Table.Tr key={s.id} opacity={s.hidden ? 0.55 : 1}>
                    <Table.Td>{fmtTime(s.started_at)}</Table.Td><Table.Td ta="right" className="num">{s.n_new}</Table.Td>
                    <Table.Td><Group gap={6}><SessionBadge status={s.status} />{s.promoted_version && <Text size="sm">v{s.promoted_version}</Text>}</Group></Table.Td>
                    <Table.Td ta="right"><Group gap={4} justify="flex-end" wrap="nowrap"><Button size="compact-sm" variant="subtle" color="stream.7" onClick={() => setLog(s)}>Log</Button>
                      <Button size="compact-sm" variant="subtle" color="gray" onClick={() => hideSession(s, !s.hidden)}>{s.hidden ? 'Show' : 'Hide'}</Button></Group></Table.Td>
                  </Table.Tr>
                ))}
              </Table.Tbody>
            </Table>
          </Table.ScrollContainer>
          {!visibleSessions.length && <Text p="lg" c="dimmed">No sessions yet.</Text>}
        </Card>
      </SimpleGrid>

      <Modal opened={!!log} onClose={() => setLog(null)} title="Session log" size="lg" centered>
        {log && <ScrollArea h={320}><Code block>{`${log.status}: ${log.reason}\n\n${log.log}`}</Code></ScrollArea>}
      </Modal>
    </>
  );
}
