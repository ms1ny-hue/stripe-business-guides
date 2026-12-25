# Get a message while it happens

> and not in the morning after

Set up two alerts on our payment records.

- Card testing, every 5 minutes: at least 20 tries in the last 15 minutes and at least 70 percent refused, without our own retries of saved cards. This one should wake somebody up.
- One country, every hour: at least 10 tries in the last 24 hours and half of them refused. This one can wait for the morning.

First look at our last 90 days and tell me how often each alert would have gone off. Change the limits until a normal week is quiet. Say in the message what to look at first. Never put names, emails or card digits in the message.

Prove it by replaying three moments: in the middle of an attack (it goes off), a normal evening (quiet), and the hour in which we retry saved cards (quiet).
