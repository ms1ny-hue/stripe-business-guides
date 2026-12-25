/** Reads the settings once, at the start. A missing one stops the shop at the door, not at the first sale. */
export function readSettings(env = process.env) {
  const need = name => { if (!env[name]) throw new Error(`The setting ${name} is missing.`); return env[name]; };
  const key = need('STRIPE_KEY');
  if (!/^(sk|rk)_test_/.test(key)) throw new Error('This practice shop only starts with a Stripe test key.');
  return {
    key, webhookSecret: need('STRIPE_WEBHOOK_SECRET'), adminToken: need('ADMIN_TOKEN'), site: need('SITE_URL').replace(/\/$/, ''), database: need('DATABASE_URL'),
    // Only the rehearsal sets this. Without it, the shop talks to Stripe itself.
    stripeAt: env.STRIPE_AT ? new URL(env.STRIPE_AT) : null, port: Number(env.PORT || 3000),
  };
}
