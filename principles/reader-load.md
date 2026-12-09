# Reader load (L2 to L4)

Reader load is the work a reader must do to follow the paper. It has two independent axes: distance and load. This file adapts the minimize-reader-load principle from pstack to papers.

## Distance: jumps between a question and its answer

A reader meets a term, a symbol or a result and asks "what is this?". Count the jumps they need to find the answer.

- Define a term or symbol where the reader first needs it, not pages earlier.
- Put the setup next to the result that depends on it. A result whose setting is only in the appendix makes the reader leave the page.
- When you refer back, give a one-clause reminder instead of only a pointer. Write "the confidence filter that drops low-score segments (Sec. 3.2)", not "the filter (Sec. 3.2)".
- Avoid forward references ("see Sec. 5") unless the reader can continue without following them.
- Make each figure and table readable alone. Its caption says what is shown, what to look at, and the takeaway.

## Load: what the reader must hold in mind

- Introduce few new concepts per paragraph, usually one or two.
- Introduce an acronym or a symbol only when the paper uses it often enough to save the reader effort. A symbol used once should be words.
- Give each symbol one meaning, and keep parallel variants easy to tell apart. When there are G1, G2 and G3, say once what the index counts.
- State hidden assumptions where they apply.
- A notation table backs up definitions in the text. It does not replace them.

## Order of explanation

- Give the intuition before the formalism.
- For a new concept, give an example before the general statement.
- Go from what the reader knows to what is new. `principles/academic-writing.md` applies the same order inside sentences.

## Tests

- **30-second test:** wherever a term, a symbol or a claim appears, a reader from the target audience can answer "what is this?" and "why is it here?" within 30 seconds, without leaving the page. If not, cut distance or load.
- **Skim path:** the title, abstract, Figure 1, section headings, first sentences of paragraphs and the captions tell the story on their own.
