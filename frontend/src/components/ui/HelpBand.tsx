import { useConfig } from '../../lib/config-context';

/** "Talk to a person" band. Channels not offered by configuration are not rendered. */
export function HelpBand({ shares }: { shares: string }) {
  const { config } = useConfig();
  const channels = config?.support.channels ?? [];
  const chat = channels.includes('chat');
  const phone = channels.includes('phone') && Boolean(config?.support.phone);
  return (
    <aside id="help" className="helpband" aria-labelledby="help-h">
      <div className="container-page">
        <h2 id="help-h" className="h3">Talk to a person</h2>
        <p>We will share: {shares}. We do not share card details or unrelated records.</p>
        {(chat || phone) && (
          <div className="my-2.5 flex flex-wrap gap-2.5">
            {chat && <a className="pill pill-chat" href="#help">Chat with us</a>}
            {phone && config && <a className="pill pill-call" href={`tel:${config.support.phone.replace(/\s+/g, '')}`}>Call us</a>}
          </div>
        )}
        {config?.support.hours && <p className="text-xs text-text-muted">{config.support.hours}</p>}
      </div>
    </aside>
  );
}
