import { Link } from 'react-router-dom';
import { formatDateTime } from '../../lib/format';
import type { OrderStatus } from '../../types';
import { Chip, type ChipTone } from './Chip';

const COLLECTION: Record<string, { tone: ChipTone; text: string; copy: string; help?: boolean }> = {
  collected: { tone: 'ok', text: 'Old unit collected', copy: 'Your old appliance was collected.' },
  declined: { tone: 'info', text: 'Collection declined', copy: 'Collection of the old appliance was declined at the door.' },
  exceptioned: { tone: 'attn', text: 'Collection problem', copy: 'We could not collect your old appliance. We will contact you.', help: true },
  not_requested: { tone: 'info', text: 'Not requested', copy: 'You did not ask for collection.' },
};

interface Props {
  status: OrderStatus;
  reportPath: string;
  locale: string;
}

/** Delivered notice, collection result and registration as message text. There is no My Appliances page. */
export function AfterDeliveryPanel({ status, reportPath, locale }: Props) {
  if (!status.delivered_at) return null;
  const collection = status.collection ? COLLECTION[status.collection.status] : undefined;
  return (
    <section aria-labelledby="del-h">
      <h2 id="del-h">After delivery</h2>
      <div className="notice notice-success">
        <span className="icon-dot" aria-hidden="true">{'\u2713'}</span>
        <div className="flex-1">
          <p className="notice-title">
            <Chip tone="ok">Delivered</Chip> Your appliance was delivered
          </p>
          <p>
            Delivered on {formatDateTime(status.delivered_at, locale)}.{' '}
            {collection && (
              <>
                <Chip tone={collection.tone}>{collection.text}</Chip> {collection.copy}
              </>
            )}
          </p>
          {collection?.help && <a className="btn" href="#help">Contact support</a>}
          {status.asset && (
            <p>
              Your appliance is registered to you. <Chip tone={status.asset.registration_status === 'registered' ? 'ok' : 'prog'}>{status.asset.registration_status === 'registered' ? 'Registered' : 'Registering'}</Chip>{' '}
              Appliance reference: <span className="sh-ref">serial {status.asset.serial_number}</span>. Welcome to My Appliances.
            </p>
          )}
        </div>
      </div>
      <p className="sh-sm">
        Is something wrong with your delivered appliance? <Link to={reportPath}>Report damage</Link>
      </p>
    </section>
  );
}
