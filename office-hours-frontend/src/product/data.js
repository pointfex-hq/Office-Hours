import originalMessages from '../api/fixtures/messages.json';
import originalKnowledge from '../api/fixtures/knowledge.json';
import originalVoice from '../api/fixtures/voice.json';

export const voiceSamples = originalVoice.samples;

export const channels = {
  gmail: { label: 'Gmail', description: 'Review replies in the original email thread.' },
  whatsapp: { label: 'WhatsApp Business', description: 'Handle one-to-one messages within the service window.' },
};

export const plans = [
  { id: 'solo', name: 'Solo', description: 'Start with one inbox and review every reply.', limits: '1 connected channel', autopilot: false },
  { id: 'duo', name: 'Duo', description: 'Bring email and WhatsApp to the same desk.', limits: '2 connected channels', autopilot: false },
  { id: 'autopilot', name: 'Autopilot', description: 'Let routine messages follow the rules you set.', limits: '2 connected channels', autopilot: true },
];

export const replyTypes = [
  { id: 'accept', label: 'Accept', icon: 'check', description: 'Confirm or agree' },
  { id: 'reject', label: 'Reject', icon: 'close', description: 'Set a clear boundary' },
  { id: 'neutral', label: 'Neutral', icon: 'dash', description: 'Ask or acknowledge' },
];

export const example = {
  name: 'Maya Chen',
  sender: 'maya@example.com',
  subject: 'Could we move Thursday’s call?',
  body: 'Hi! Could we move our Thursday call to next Tuesday afternoon? I’m free after 2 pm.',
  variables: { name: 'Maya', time: 'Tuesday at 2:30 pm', signer: 'Alex' },
  options: {
    accept: 'Hi {{name}},\n\n{{time}} works for me. I’ll update the calendar invite.\n\nThanks,\n{{signer}}',
    reject: 'Hi {{name}},\n\nI can’t make {{time}}. Could you send me two other times that work for you?\n\nThanks,\n{{signer}}',
    neutral: 'Hi {{name}},\n\nThanks for the heads-up. I’ll check my calendar for {{time}} and get back to you.\n\nThanks,\n{{signer}}',
  },
};

export const tutorial = {
  gmail: [
    { title: 'Choose a Gmail account', body: 'Choose which inbox you want to use for your workspace. A real setup would ask you to grant access in Google.' },
    { title: 'Review permissions', body: 'For a real connection, review Google’s consent screen and confirm the selected account. The Gmail connection needs permission to read incoming messages and send replies in their original threads.' },
    { title: 'Try a sample connection', body: 'Use the sample account and OAuth client ID. In a live setup, the app would send you to Google for consent.' },
  ],
  whatsapp: [
    { title: 'Find your business number', body: 'In Meta Business Suite, locate the WhatsApp Business number you want to use.' },
    { title: 'Locate your phone number ID', body: 'In the Meta app dashboard, open WhatsApp and look under API Setup for the phone number ID and access token.' },
    { title: 'Try a sample connection', body: 'Practice with the sample phone number ID and token below.' },
  ],
};

export function previewReply(template, values) {
  return template.replace(/\{\{(\w+)\}\}/g, (placeholder, key) => values[key] ?? placeholder);
}

export function replyVariables(template) {
  const matches = template.matchAll(/\{\{(\w+)\}\}/g);
  return [...new Set(Array.from(matches, ([, key]) => key))];
}

export function hoursLeft(message, now = Date.now()) {
  return 24 - (now - message.receivedAt) / 3600000;
}

export function messageHold(message, now = Date.now()) {
  if (message.channel === 'whatsapp' && hoursLeft(message, now) <= 0) {
    return 'The 24-hour WhatsApp window has expired. Wait for a new message or hand off to a person.';
  }
  return message.hold || '';
}

export function createSampleMessage(channel, signer, id = 'sample-main') {
  if (channel === 'whatsapp') {
    return {
      id, channel, subject: 'Updated delivery details',
      name: 'Nadia Rahman', sender: '+880 17** *** 314',
      body: 'Hi, could you confirm whether you can deliver the order on Friday morning?',
      receivedAt: Date.now(), status: 'review', confidence: 'routine',
      variables: { name: 'Nadia', time: 'Friday morning', signer },
      options: {
        accept: 'Hi {{name}}, yes, we can deliver on {{time}}. Thanks, {{signer}}',
        reject: 'Hi {{name}}, we can’t deliver on {{time}}. Could we arrange another time? Thanks, {{signer}}',
        neutral: 'Hi {{name}}, I’ll confirm whether {{time}} is available and follow up. Thanks, {{signer}}',
      },
    };
  }
  return { ...example, id, channel, receivedAt: Date.now(), status: 'review', confidence: 'routine', variables: { ...example.variables, signer } };
}

function adaptMessage(item, signer, now) {
  const name = item.sender.name.split(' ')[0];
  const decision = item.decision;
  const hold = item.replyToMismatch || item.isGroupMail
    ? 'This message needs a human handoff before any reply.'
    : '';
  return {
    id: item.id,
    channel: item.channel,
    name: item.sender.name,
    sender: item.sender.maskedAddress,
    subject: item.subject || 'WhatsApp conversation',
    body: item.body,
    receivedAt: now - item.hoursAgo * 3600000,
    status: ['sent', 'delivered'].includes(decision.status) ? 'sent' : 'review',
    hold,
    confidence: 'exception',
    evidence: decision.evidence || [],
    variables: { name, signer },
    options: {
      accept: decision.draftBody || 'Hi {{name}}, I can help with that. Please send any additional details.\n\n{{signer}}',
      reject: 'Hi {{name}}, I’m unable to approve this request as it stands. Please let me know if you’d like to discuss an alternative.\n\n{{signer}}',
      neutral: 'Hi {{name}}, thank you for reaching out. I’ll review your message and follow up with next steps.\n\n{{signer}}',
    },
  };
}

export function newWorkspace(signer) {
  const now = Date.now();
  const messages = [
    createSampleMessage('gmail', signer),
    createSampleMessage('whatsapp', signer, 'sample-whatsapp'),
    ...originalMessages.map((item) => adaptMessage(item, signer, now)),
  ];
  return {
    plan: '', paused: false, channels: {}, messages, audit: [], tokens: 0,
    knowledge: originalKnowledge.filter(({ status }) => status === 'published'),
    behavior: {
      tone: 'Warm, concise and direct.',
      role: 'Help me answer routine questions and scheduling requests.',
      instructions: 'Use the information in my published knowledge notes.',
      exceptions: 'Billing disputes, sensitive requests and messages that need my judgment.',
      allowlist: 'maya@example.com, +880 17** *** 314',
      defaultReply: 'neutral',
    },
    voice: 'Use short paragraphs and end with a clear next step.',
  };
}

export function logEvent(data, label, details = {}) {
  return { ...data, audit: [{ id: crypto.randomUUID(), time: Date.now(), label, ...details }, ...data.audit] };
}
