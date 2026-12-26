# Let only buyers watch

> A pass that is made for one visit, and runs out

My video is on Mux with the `signed` playback policy. Make a pass on the server when a buyer opens the lesson. Use Mux's own library, and read Mux's page about secure playback first.

- Check our own list before every pass. No sale, no pass.
- The pass runs out, but later than the end of the video, with room for a pause. If it runs out earlier, the video stops in the middle.
- Sign separate passes for the video, its picture and the small pictures on the timeline.
- For the free taste, put `asset_start_time` and `asset_end_time` inside the signed part. No timeline pictures there, because they show the whole lesson.
- The private key stays on the server. Search our code and the page's source for it.

Prove it: try no pass, an old pass, a pass for another lesson, and one that we changed by hand.
