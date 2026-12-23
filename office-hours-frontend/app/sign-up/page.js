import { Suspense } from 'react';
import { AccountForm } from '../../src/product/account';

export const metadata = { title: 'Create your workspace' };

export default function SignUp() {
  return <Suspense><AccountForm mode="sign-up" /></Suspense>;
}
