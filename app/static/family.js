// For one relative, chosen by the person at home. It only watches: where things stand, never health details.
import { $, connect, el } from "/common.js";

const token = location.pathname.split("/").pop(), main = $("main"), foot = $("foot");
const by = { car: "car", auto: "auto", bike: "bike", boat: "boat" };
const time = (s) => new Date(s * 1000).toLocaleTimeString("en-IN", { hour: "numeric", minute: "2-digit" });

function words({ name, status, sheltered, coming, began }) {
  if (!began) return ["Nothing to worry about", `No check is running. When one starts, this page shows you how ${name} is.`];
  if (status === "safe") return [sheltered ? `${name} reached the shelter` : `${name} is safe`, "A person confirmed this. Foresight never guesses."];
  if (status === "moving") return [`${name} left for the shelter`, "We will tell you when they say they have reached."];
  if (status === "staying") return [`${name} is staying at home`, "The officer knows why. A call from you may help them decide."];
  if (coming) return [coming.state === "there" ? `${coming.name} is with ${name}` : `${coming.name} is going to ${name}`, coming.state === "there" ? "This page changes when they confirm." : `A volunteer, by ${by[coming.vehicle]}. About ${coming.minutes} minutes.`];
  if (status === "help") return [`${name} asked for help`, "We are finding the nearest volunteer now."];
  if (status === "silent") return [`${name} has not answered yet`, "Someone is being sent to the door to look."];
  return [`Asking ${name} now`, "Foresight is talking to them. This page changes by itself."];
}

connect("person", token, {
  onState(view) {
    const [title, text] = words(view);
    document.body.dataset.mood = view.began && view.status === "safe" ? "safe" : "";
    main.replaceChildren(el("h1", "", title), el("p", "big", text), ...(view.began && view.changed ? [el("p", "sub", `Updated ${time(view.changed)}`)] : []));
    foot.replaceChildren(el("p", "sub", `This is a practice drill. ${view.name} chose to share this with their ${view.who}. In a real emergency call 112.`));
  },
  onStatus: (ok, text = "") => { if (!ok) foot.replaceChildren(el("p", "notice", text)); },
});
