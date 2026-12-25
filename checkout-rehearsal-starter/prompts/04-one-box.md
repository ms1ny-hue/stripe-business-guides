# Pack the shop into one box

> The thing you test is the thing that sells

Package our shop as one container image that we build once and use everywhere.

- Fix the base image by its digest, and install exactly the versions in the lock file.
- Keep build tools out of the final image. Run as a user without root rights.
- No key, no .env file and no customer data in any layer. Settings come in when the container starts.
- At the start, the program checks that every setting is there and stops with a clear sentence if one is missing.
- Add a health check that also asks the database. Write next to it, in a comment, that healthy does not mean selling.

Prove it: start the image with one setting missing and show the message. List the user it runs as. Search all layers and the build history for keys, then plant a fake key, delete it in a later step, and show that the search still finds it.

If we do not use containers, do the same with what our host offers, and tell me what stays different between test and live.
