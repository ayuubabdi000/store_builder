/**
 * A short question on the page before something is taken away. Escape and "No" change nothing, and the
 * keyboard goes back to the button that asked. It starts on "No", so that Enter alone never takes anything away.
 */
export function ask(question: string, yes = "Yes", no = "No", danger = false): Promise<boolean> {
  return new Promise((answer) => {
    const box = document.createElement("dialog");
    box.className = "question";
    const words = document.createElement("div");
    words.id = "question-words";
    box.setAttribute("aria-labelledby", words.id);
    for (const line of question.split("\n").filter(Boolean)) {
      const text = document.createElement("p");
      text.textContent = line; // never as HTML, because names come from people
      words.append(text);
    }
    box.append(words);
    const buttons = document.createElement("div");
    buttons.className = "actions";
    for (const [name, look, value] of [[yes, danger ? "danger" : "", "yes"], [no, "quiet", ""]] as const) {
      const button = document.createElement("button");
      button.type = "button";
      button.className = look;
      button.textContent = name;
      button.autofocus = !value;
      button.onclick = () => box.close(value);
      buttons.append(button);
    }
    box.append(buttons);
    box.onclose = () => {
      box.remove();
      answer(box.returnValue === "yes");
    };
    document.body.append(box);
    box.showModal();
  });
}
