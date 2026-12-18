import type { Role } from './types';

export const ROUTES = {
  home: '/',
  deliveryWindow: '/delivery-window',
  fitCheck: '/fit-check',
  checkout: '/checkout',
  orders: '/orders',
  order: '/orders/:orderId',
  reportDamage: '/orders/:orderId/report-damage',
  crewJobs: '/crew/jobs',
  crewJob: '/crew/jobs/:orderId',
  care: '/care',
  careOrder: '/care/orders/:orderId',
  careCase: '/care/cases/:caseId',
  login: '/login',
} as const;

export type LayoutKind = 'shopper' | 'crew' | 'care';

export interface RouteDef {
  path: string;
  /** File name (without extension) under src/pages. */
  page: string;
  layout: LayoutKind;
  /** Roles allowed; omitted means public. */
  roles?: Role[];
}

export const ROUTE_DEFS: RouteDef[] = [
  { path: ROUTES.home, page: 'PostcodeOffersPage', layout: 'shopper' },
  { path: ROUTES.deliveryWindow, page: 'DeliveryWindowPage', layout: 'shopper' },
  { path: ROUTES.fitCheck, page: 'FitCheckPage', layout: 'shopper', roles: ['customer'] },
  { path: ROUTES.checkout, page: 'CheckoutPage', layout: 'shopper', roles: ['customer'] },
  { path: ROUTES.orders, page: 'OrderListPage', layout: 'shopper', roles: ['customer'] },
  { path: ROUTES.order, page: 'OrderConfirmationPage', layout: 'shopper', roles: ['customer'] },
  { path: ROUTES.reportDamage, page: 'DamageReportPage', layout: 'shopper', roles: ['customer', 'care'] },
  { path: ROUTES.crewJobs, page: 'CrewJobListPage', layout: 'crew', roles: ['crew'] },
  { path: ROUTES.crewJob, page: 'CrewJobPage', layout: 'crew', roles: ['crew'] },
  { path: ROUTES.care, page: 'CareOrderListPage', layout: 'care', roles: ['care', 'admin'] },
  { path: ROUTES.careOrder, page: 'CareOrderPage', layout: 'care', roles: ['care', 'admin'] },
  { path: ROUTES.careCase, page: 'CareCasePage', layout: 'care', roles: ['care', 'admin'] },
];

export function homeForRole(role: Role): string {
  if (role === 'crew') return ROUTES.crewJobs;
  if (role === 'care') return ROUTES.care;
  return ROUTES.home;
}
