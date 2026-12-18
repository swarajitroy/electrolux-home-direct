import type { ButtonHTMLAttributes, ReactNode } from 'react';
import { Link } from 'react-router-dom';

interface CommonProps {
  variant?: 'primary' | 'secondary';
  children: ReactNode;
  className?: string;
}

type ButtonProps = CommonProps & Omit<ButtonHTMLAttributes<HTMLButtonElement>, 'children' | 'className'> & { to?: undefined };
type LinkButtonProps = CommonProps & { to: string };

function classes(variant: 'primary' | 'secondary', className?: string): string {
  return ['btn', variant === 'primary' ? 'btn-primary' : '', className ?? ''].filter(Boolean).join(' ');
}

/** Uppercase 14px label, 2px radius. Pass `to` to render a router link styled as a button. */
export function Button(props: ButtonProps | LinkButtonProps) {
  if (props.to !== undefined) {
    return (
      <Link className={classes(props.variant ?? 'secondary', props.className)} to={props.to}>
        {props.children}
      </Link>
    );
  }
  const { variant = 'secondary', className, children, type, ...rest } = props;
  return (
    <button type={type ?? 'button'} className={classes(variant, className)} {...rest}>
      {children}
    </button>
  );
}
