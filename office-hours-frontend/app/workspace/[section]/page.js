import { Suspense } from 'react';
import { notFound } from 'next/navigation';
import { ReviewQueue } from '../../../src/product/review';
import { Channels, Onboarding, PackageSelection } from '../../../src/product/setup';
import { Activity, Behavior, Knowledge, Preview, Settings, Voice } from '../../../src/product/tools';

const sections = {
  inbox: ['Review inbox', ReviewQueue],
  plans: ['Packages', PackageSelection],
  setup: ['Connection guide', Onboarding],
  channels: ['Channels', Channels],
  behavior: ['AI behavior', Behavior],
  knowledge: ['Knowledge', Knowledge],
  activity: ['Activity', Activity],
  settings: ['Settings', Settings],
  voice: ['Writing voice', Voice],
  preview: ['Reply preview', Preview],
};

export function generateStaticParams() {
  return Object.keys(sections).map((section) => ({ section }));
}

export async function generateMetadata({ params }) {
  const { section } = await params;
  return { title: Object.hasOwn(sections, section) ? sections[section][0] : 'Page unavailable' };
}

export default async function WorkspaceSection({ params }) {
  const { section } = await params;
  if (!Object.hasOwn(sections, section)) notFound();
  const [, View] = sections[section];
  return <Suspense fallback={<p role="status">Opening page…</p>}><View /></Suspense>;
}
