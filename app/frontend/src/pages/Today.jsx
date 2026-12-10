import { Link } from 'react-router-dom';
import { Button, Card, Group, Progress, SimpleGrid, Stack, Text, Title } from '@mantine/core';
import { fmtTime } from '../api';
import { PageHeader, SessionBadge } from '../components';

export default function Today({ today }) {
  if (!today) return null;
  const pct = Math.min(100, Math.round((today.new_marks / today.min_new_marks) * 100));
  const s = today.last_session;
  return (
    <>
      <PageHeader title="Today" sub="What's waiting for you, and what the app will learn tonight."
        right={<Button component={Link} to="/visit/new" size="md">New visit</Button>} />
      <SimpleGrid cols={{ base: 1, md: 3 }} spacing="lg">
        <Card className="surface">
          <Stack gap={6}>
            <Text c="dimmed" size="sm">Treatments waiting for your mark</Text>
            <Title order={2} fz={48} className="num">{today.waiting}</Title>
            <Button component={Link} to="/reviews" variant="light" mt="sm">Open reviews</Button>
          </Stack>
        </Card>
        <Card bg="cedar.8" c="#F3F7F1" withBorder={false}>
          <Stack gap={8}>
            <Text size="sm" c="cedar.2">Next training session</Text>
            <Title order={3} c="#F3F7F1">{today.next_run ? fmtTime(today.next_run) : 'Not scheduled'}</Title>
            <Text size="sm" c="cedar.2">Needs {today.min_new_marks} new marks. {today.new_marks} so far; below that, the session is skipped.</Text>
            <Progress value={pct} color="fern.2" bg="cedar.7" size="md" radius="xl" aria-label="New marks toward the minimum" />
          </Stack>
        </Card>
        <Card className="surface">
          <Stack gap={8}>
            <Text c="dimmed" size="sm">Active policy</Text>
            <Title order={3}>v{today.active_policy?.version}, {today.active_policy?.family}</Title>
            <Group gap="xs">
              <Text size="sm" c="dimmed">Last session</Text>
              {s ? <SessionBadge status={s.status} /> : <Text size="sm">none yet</Text>}
            </Group>
            {s && <Text size="sm" c="dimmed">{fmtTime(s.started_at)}: {s.reason}</Text>}
            <Button component={Link} to="/learning" variant="light" mt="xs">Open learning</Button>
          </Stack>
        </Card>
      </SimpleGrid>
      <Group mt="xl" gap="xl">
        <Text c="dimmed">{today.patients} active patients</Text>
        <Text c="dimmed">{today.visits} visits recorded</Text>
      </Group>
    </>
  );
}
