import { Link } from 'react-router-dom';
import { Button, Group, Progress, Stack, Text, Title } from '@mantine/core';
import { fmtTime } from '../api';
import { PageHeader, SessionBadge } from '../components';

export default function Today({ today }) {
  if (!today) return null;
  const pct = Math.min(100, Math.round((today.new_marks / today.min_new_marks) * 100));
  const session = today.last_session;
  const policy = today.active_policy;

  return (
    <>
      <PageHeader title="Today" right={<Button component={Link} to="/visit/new">New visit</Button>} />
      <div className="dashboard-grid">
        <section className="dashboard-panel review-queue">
          <Title order={2} size="h4">Review queue</Title>
          <div className="queue-total">
            <Text className="queue-number num">{today.waiting}</Text>
            <Text c="dimmed">Treatments waiting for review</Text>
          </div>
          <Button component={Link} to="/reviews" variant="light" w="fit-content">Open reviews</Button>
        </section>

        <section className="dashboard-panel training-status">
          <Title order={2} size="h4">Training status</Title>
          <dl className="details-list">
            <div>
              <dt>Next session</dt>
              <dd>{today.next_run ? fmtTime(today.next_run) : 'Not scheduled'}</dd>
            </div>
            <div>
              <dt>Active policy</dt>
              <dd>{policy ? `v${policy.version} · ${policy.family}` : '—'}</dd>
            </div>
            <div>
              <dt>Last session</dt>
              <dd>{session ? <SessionBadge status={session.status} /> : 'None yet'}</dd>
            </div>
          </dl>
          {session && <Text size="sm" c="dimmed">{fmtTime(session.started_at)} · {session.reason}</Text>}
          <Stack gap={8} mt="md">
            <Group justify="space-between" gap="xs">
              <Text size="sm" fw={600}>New marks toward training</Text>
              <Text size="sm" className="num">{today.new_marks} / {today.min_new_marks}</Text>
            </Group>
            <Progress value={pct} size="sm" aria-label="New marks toward the minimum" />
            <Text size="xs" c="dimmed">Training is skipped below the minimum.</Text>
          </Stack>
          <Button component={Link} to="/learning" variant="default" mt="lg" w="fit-content">Open learning</Button>
        </section>

        <dl className="dashboard-panel dashboard-totals">
          <div><dt>Active patients</dt><dd className="num">{today.patients}</dd></div>
          <div><dt>Visits recorded</dt><dd className="num">{today.visits}</dd></div>
        </dl>
      </div>
    </>
  );
}
