import { Suspense } from 'react';
import { AccountForm } from '../../src/product/account';

export const metadata = { title: 'Sign in' };

export default function SignIn() {
  return <Suspense><AccountForm mode="sign-in" /></Suspense>;
}
