import { Badge, Group, Stack, Text, Title } from '@mantine/core';

export function Logo() {
  return (
    <Group gap={10}>
      <svg aria-hidden="true" width="28" height="28" viewBox="0 0 28 28" fill="none" stroke="#B9D69B" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
        <path d="M14 3v22" /><path d="M14 7l-6 4h12z" /><path d="M14 11l-8 6h16z" /><path d="M14 16l-10 6h20z" />
      </svg>
      <Text ff="heading" fw={700} fz={24} c="#F3F7F1" style={{ letterSpacing: '-0.01em' }}>Sucèdre</Text>
    </Group>
  );
}

export function PageHeader({ title, sub, right }) {
  return (
    <Group component="header" className="page-header" justify="space-between" align="flex-end" wrap="wrap" gap="md">
      <Stack gap={6} maw={680}>
        <Title order={1} className="page-title">{title}</Title>
        {sub && <Text c="dimmed" size="sm">{sub}</Text>}
      </Stack>
      {right}
    </Group>
  );
}

export function MarkBadge({ feedback }) {
  if (!feedback) return <Badge color="resin.1" c="resin.8" variant="filled">Waiting for review</Badge>;
  return feedback.reward === 1
    ? <Badge color="fern.1" c="fern.9" variant="filled">Marked correct</Badge>
    : <Badge color="poppy.1" c="poppy.8" variant="filled">Marked wrong</Badge>;
}

const STATUS = {
  promoted: ['fern.1', 'fern.9', 'Promoted'],
  kept: ['stream.1', 'stream.8', 'Kept current policy'],
  skipped: ['resin.1', 'resin.8', 'Skipped'],
  failed: ['poppy.1', 'poppy.8', 'Failed'],
  running: ['gray.2', 'gray.8', 'Running'],
};
export function SessionBadge({ status }) {
  const [bg, c, label] = STATUS[status] || STATUS.running;
  return <Badge color={bg} c={c} variant="filled">{label}</Badge>;
}

export function SubtypeSwatch({ color }) {
  return <span style={{ width: 10, height: 10, borderRadius: 3, background: color, display: 'inline-block' }} />;
}
