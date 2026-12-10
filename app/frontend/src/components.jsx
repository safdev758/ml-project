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

export function Contours({ style }) {
  return (
    <svg className="contour" aria-hidden="true" width="520" height="900" viewBox="0 0 520 900" fill="none" stroke="#2C5A45" strokeWidth="1.2"
      style={{ left: -120, top: 180, opacity: 0.5, ...style }}>
      <path d="M40 420c60-90 170-120 250-70s110 170 40 230-210 60-260-10-80-60-30-150z" />
      <path d="M70 430c50-70 140-95 205-55s90 135 33 185-170 48-210-8-65-50-28-122z" />
      <path d="M100 440c40-52 108-70 158-40s68 100 25 138-128 36-158-6-50-38-25-92z" />
      <path d="M130 450c28-35 74-48 108-27s47 68 17 94-88 25-108-4-34-26-17-63z" />
      <path d="M160 462c16-20 42-27 62-15s27 39 10 54-50 14-62-2-19-15-10-37z" />
      <path d="M-20 700c120-40 260-30 360 40s170 90 230 60" />
      <path d="M-20 740c120-40 250-28 350 40s170 92 240 62" />
      <path d="M-20 160c90 30 200 20 280-30s180-70 260-30" />
    </svg>
  );
}

export function PageHeader({ title, sub, right }) {
  return (
    <Group justify="space-between" align="flex-end" wrap="wrap" mb={28} gap="md">
      <Stack gap={6} maw={680}>
        <Title order={1} className="page-title">{title}</Title>
        {sub && <Text c="#4C5A51" size="md">{sub}</Text>}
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
