import './shopper.css';

interface Props {
  appliance: string;
  postcode: string;
  services: string;
  window: string | null;
}

export function SelectionSummary({ appliance, postcode, services, window }: Props) {
  return (
    <aside className="sh-summary" aria-labelledby="sum-h">
      <h2 id="sum-h">Your selection</h2>
      <div className="sb">
        <div className="sh-row"><span>Appliance</span><span className="amt">{appliance}</span></div>
        <div className="sh-row"><span>Postcode</span><span className="amt">{postcode}</span></div>
        <div className="sh-row"><span>Services</span><span className="amt">{services}</span></div>
        <div className="sh-row"><span>Window</span><span className="amt">{window ?? 'Not chosen yet'}</span></div>
        <p className="sh-cap">Prices are shown at the next steps, exactly as our system returns them.</p>
      </div>
    </aside>
  );
}
