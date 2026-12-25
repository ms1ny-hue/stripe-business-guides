// Every call to Stripe is in this file. Stripe API version 2026-12-16.endive, stripe-node 23.4.0.
/** @import Stripe from 'stripe' */

/**
 * The setting that decides who carries a loss. It cannot be changed later for an account.
 * brand 'yours':  the customer buys from you. You carry the losses.
 * brand 'theirs': the customer buys from the seller. Stripe can carry them.
 * @param {Stripe} stripe
 */
// [guide:seller]
export function createSeller(stripe, {id, email, name, brand = 'yours', country = 'us'}) {
  const yours = brand === 'yours';
  return stripe.v2.core.accounts.create({
    contact_email: email, display_name: name, identity: {country},
    dashboard: yours ? 'express' : 'full',
    defaults: {responsibilities: {losses_collector: yours ? 'application' : 'stripe', fees_collector: yours ? 'application' : 'stripe'}},
    configuration: yours
      ? {recipient: {capabilities: {stripe_balance: {stripe_transfers: {requested: true}}}}}
      : {merchant: {capabilities: {card_payments: {requested: true}}}},
    metadata: {seller: id}, include: ['configuration.recipient', 'configuration.merchant', 'requirements'],
  }, {idempotencyKey: `seller-${id}`});
}
// [/guide:seller]

/** One link, for one use, to Stripe's own form for name, ID and bank account. Never mail it: show it to the signed-in seller. @param {Stripe} stripe */
export const sellerForm = (stripe, account, {back, again}) => stripe.v2.core.accountLinks.create({
  account, use_case: {type: 'account_onboarding', account_onboarding: {collection_options: {fields: 'eventually_due'}, return_url: back, refresh_url: again}},
});

/** Coming back from the form does not mean that it is finished. Ask. @param {Stripe} stripe */
export async function sellerReady(stripe, account) {
  const a = await stripe.v2.core.accounts.retrieve(account, {include: ['configuration.recipient']});
  return a.configuration?.recipient?.capabilities?.stripe_balance?.stripe_transfers?.status === 'active';
}

// [guide:checkout]
/** The same sale in the three setups. Only these few lines differ. */
export function checkoutParams({setup, order, name, amount, cut, account, site}) {
  const base = {
    mode: /** @type {const} */ ('payment'), client_reference_id: order, success_url: `${site}/thanks`,
    line_items: [{quantity: 1, price_data: {currency: 'usd', unit_amount: amount, product_data: {name}}}],
  };
  if (setup === 'direct') // the payment belongs to the seller
    return {params: {...base, payment_intent_data: {application_fee_amount: cut, metadata: {order}}}, options: {stripeAccount: account}};
  if (setup === 'destination') // it is yours, and one seller gets a share at once
    return {params: {...base, payment_intent_data: {application_fee_amount: cut, transfer_data: {destination: account}, metadata: {order}}}};
  return {params: {...base, payment_intent_data: {transfer_group: order, metadata: {order}}}}; // it is yours, shares follow later
}
// [/guide:checkout]
/** @param {Stripe} stripe */
export const createCheckout = (stripe, sale) => { const {params, options} = checkoutParams(sale); return stripe.checkout.sessions.create(params, {...options, idempotencyKey: `checkout-${sale.order}`}); };

// [guide:refund]
/** A refund where the sale is undone for everybody, whatever the setup. */
export function refundParams({setup, payment, cents, account}) {
  const base = {payment_intent: payment, ...(cents ? {amount: cents} : {})};
  if (setup === 'direct') return {params: {...base, refund_application_fee: true}, options: {stripeAccount: account}};
  if (setup === 'destination') return {params: {...base, reverse_transfer: true, refund_application_fee: true}};
  return {params: base}; // the shares come back one by one: see desk.mjs
}
// [/guide:refund]
/** @param {Stripe} stripe */
export const refund = (stripe, r) => { const {params, options} = refundParams(r); return stripe.refunds.create(params, {...options, idempotencyKey: r.key}); };

/** source_transaction ties the share to this payment, so Stripe moves it when that money has arrived. @param {Stripe} stripe */
export const sendShare = (stripe, {order, seller, account, cents, charge, tries = 0}) => stripe.transfers.create(
  {amount: cents, currency: 'usd', destination: account, source_transaction: charge, metadata: {order, seller}},
  {idempotencyKey: `share-${order}-${seller}-${tries}`});

/** @param {Stripe} stripe */
export const takeBack = (stripe, {transfer, cents, total}) => stripe.transfers.createReversal(transfer, {amount: cents}, {idempotencyKey: `back-${transfer}-${total}`});

/** Undo a lost dispute in the second setup: the whole transfer, and your cut with it. @param {Stripe} stripe */
export const takeBackAll = (stripe, {transfer, cents}) => stripe.transfers.createReversal(transfer, {amount: cents, refund_application_fee: true}, {idempotencyKey: `back-${transfer}-${cents}`});
