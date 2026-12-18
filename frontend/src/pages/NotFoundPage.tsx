import { Button } from '../components/ui/Button';
import { ROUTES } from '../routes';

export default function NotFoundPage() {
  return (
    <div>
      <h1>We could not find that page</h1>
      <p>The address may be wrong or the page may have moved. Nothing has been changed.</p>
      <div className="actions"><Button to={ROUTES.home} variant="primary">Go to the start</Button></div>
    </div>
  );
}
