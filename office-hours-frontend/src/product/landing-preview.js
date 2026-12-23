'use client';

import { useState } from 'react';
import { example, previewReply, replyTypes } from './data';
import { Icon } from './ui';

export function LandingPreview() {
  const [choice, setChoice] = useState('accept');
  const sampleReply = previewReply(example.options[choice], example.variables).split('\n\n')[1];

  return (
    <div className="hero-board" aria-label="Interactive sample reply">
      <div className="hero-board-heading"><span><Icon name="inbox" size={17} /> The correspondence desk</span><span>Demo preview</span></div>
      <div className="preview-sheet">
        <div className="preview-message"><span className="sample-avatar" aria-hidden="true">MC</span><div><strong>{example.name}</strong><p>{example.subject}</p></div><span className="preview-channel"><Icon name="mail" size={16} /> Gmail</span></div>
        <div className="preview-reply">
          <div className="preview-label"><Icon name="feather" size={16} /> Reply drafts</div>
          <fieldset className="reply-options"><legend className="sr-only">Sample reply choice</legend>{replyTypes.map(({ id, label, icon }) => (
            <label key={id} className={choice === id ? 'selected' : ''}><input type="radio" name="landing-reply" checked={choice === id} onChange={() => setChoice(id)} /><Icon name={icon} size={15} />{label}</label>
          ))}</fieldset>
          <div className="sample-reply" aria-live="polite" key={choice}><span>Hi Maya,</span><p>{sampleReply}</p></div>
        </div>
        <div className="preview-foot"><span><i /> In review</span><span><Icon name="edit" size={15} /> Editable before sending</span></div>
      </div>
    </div>
  );
}
