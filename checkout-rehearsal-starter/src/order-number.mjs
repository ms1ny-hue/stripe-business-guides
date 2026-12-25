import {randomBytes} from 'node:crypto';
/** An order number that nobody can guess. */
export const orderNumber = () => `FK-${randomBytes(9).toString('base64url')}`;
