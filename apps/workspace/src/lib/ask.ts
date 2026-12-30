/**
 * A short question on the page before something is taken away. Escape and "No" change nothing, and the
 * keyboard goes back to the button that asked.
 */
export function ask(question: string, yes = "Yes", no = "No", danger = false): Promise<boolean> {
  return new Promise((answer) => {
    const box = document.createElement("dialog");
    box.className = "question";
    box.setAttribute("aria-label", "Question");
    for (const line of question.split("\n").filter(Boolean)) {
      const text = document.createElement("p");
      text.textContent = line; // never as HTML, because names come from people
      box.append(text);
    }
    const buttons = document.createElement("div");
    buttons.className = "actions";
    for (const [name, look, value] of [[yes, danger ? "danger" : "", "yes"], [no, "quiet", ""]] as const) {
      const button = document.createElement("button");
      button.type = "button";
      button.className = look;
      button.textContent = name;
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
