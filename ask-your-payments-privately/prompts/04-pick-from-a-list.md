# Let the local AI choose the question

> The AI sorts, and it can only choose from your list

Connect our program to Ollama on this computer. The model gets the text from my colleague and returns one name from a fixed list of questions, plus a period from a fixed list. Use Ollama's structured outputs with an enum, and check the answer again in our own code. Add "none" for everything else, and for any request to change, send, refund or delete.

The program finds the customer in our records by itself: email, then full name, then one part of the name. Two matches means: ask which one.

Prove it: write 40 test questions the way my colleagues type, with spelling mistakes, pasted emails and requests that must end in "none". Run them on the real model and show me a table of the wrong ones. Tell me the score. If it is under 90%, try a larger model before you change the test questions.
