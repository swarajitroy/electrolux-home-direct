import { Button } from '../ui/Button';
import { Notice } from '../ui/Notice';
import { ROUTES } from '../../routes';

export type PaymentState =
  | { kind: 'declined' }
  | { kind: 'window_gone' }
  | { kind: 'price_expired' }
  | { kind: 'pending' }
  | { kind: 'replay' }
  | { kind: 'offline' }
  | { kind: 'no_card' }
  | { kind: 'error' };

interface Props {
  state: PaymentState;
  heldUntil: string;
  onTryAnotherCard: () => void;
  onUpdatePrice: () => void;
  onCheckAgain: () => void;
  onShowEarlier: () => void;
  onTryAgain: () => void;
}

const HELP = <a className="btn" href="#help">Contact support</a>;

export function PaymentStateNotice({ state, heldUntil, onTryAnotherCard, onUpdatePrice, onCheckAgain, onShowEarlier, onTryAgain }: Props) {
  switch (state.kind) {
    case 'declined':
      return (
        <Notice variant="error" title="Your card was not approved">
          <p>No order was created and nothing was charged. Your window is still held until {heldUntil}.</p>
          <div className="actions"><Button variant="primary" onClick={onTryAnotherCard}>Try another card</Button>{HELP}</div>
        </Notice>
      );
    case 'window_gone':
      return (
        <Notice title="That window is no longer available">
          <p>The window you chose is no longer available. Nothing has been booked and nothing was charged. Choose another window. Your services and measurements are kept.</p>
          <div className="actions"><Button variant="primary" to={ROUTES.deliveryWindow}>Choose another window</Button>{HELP}</div>
        </Notice>
      );
    case 'price_expired':
      return (
        <Notice title="This price has expired">
          <p>Check it again. Nothing has been charged.</p>
          <div className="actions"><Button variant="primary" onClick={onUpdatePrice}>Update price</Button></div>
        </Notice>
      );
    case 'pending':
      return (
        <Notice variant="pending" title="We are still checking">
          <p>We are still checking this. Nothing has been confirmed yet. You do not need to pay again; if you try again we will show the result of your earlier request.</p>
          <div className="actions"><a className="btn btn-primary" href="#help">Contact support</a><Button onClick={onCheckAgain}>Check again</Button></div>
        </Notice>
      );
    case 'replay':
      return (
        <Notice title="We found your earlier request">
          <p>We found your earlier request and have shown its result.</p>
          <div className="actions"><Button variant="primary" onClick={onShowEarlier}>Show my earlier result</Button></div>
        </Notice>
      );
    case 'offline':
      return (
        <Notice variant="error" title="You appear to be offline">
          <p>You appear to be offline. Nothing has been submitted.</p>
          <div className="actions"><Button variant="primary" onClick={onTryAgain}>Try again</Button></div>
        </Notice>
      );
    case 'no_card':
      return (
        <Notice variant="error" title="Enter your card details first">
          <p>Enter your card details in the payment provider's fields above, then select Pay and place order. Nothing has been submitted.</p>
        </Notice>
      );
    default:
      return (
        <Notice variant="error" title="We could not place your order">
          <p>Something went wrong. Check whether your order appears in your orders before paying again. Nothing further has been taken.</p>
          <div className="actions"><Button variant="primary" onClick={onTryAgain}>Try again</Button>{HELP}</div>
        </Notice>
      );
  }
}
