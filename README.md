<p align="center">
  <img src="docs/icon.png" alt="SpaceJump logo" width="160">
</p>

<h1 align="center">SpaceJump</h1>

<p align="center"><b>Talk to your Android phone. It taps, types and scrolls for you.</b></p>

<p align="center">
  <a href="https://github.com/ManiraM-1/spacejump/releases/latest"><img alt="Download the latest APK" src="https://img.shields.io/badge/download-latest%20APK-9BEA2E?style=for-the-badge&logo=android&logoColor=white"></a>
  <a href="https://github.com/ManiraM-1/spacejump/actions/workflows/build-apk.yml"><img alt="Build status" src="https://img.shields.io/github/actions/workflow/status/ManiraM-1/spacejump/build-apk.yml?branch=main&label=build&style=for-the-badge"></a>
  <img alt="Android 11 or newer" src="https://img.shields.io/badge/android-11%2B-3FB045?style=for-the-badge&logo=android&logoColor=white">
  <a href="LICENSE"><img alt="License: Apache 2.0" src="https://img.shields.io/badge/license-Apache%202.0-232552?style=for-the-badge"></a>
</p>

<h3 align="center">Say what you want. Watch your phone do it.</h3>

SpaceJump is a voice-driven AI agent that operates your Android phone in real time. Tap
**Talk**, leave the app and say one sentence. SpaceJump turns it into every step it takes,
across apps:

- *"Open WhatsApp and tell Ravi I'm 10 minutes late"*
- *"Find the nearest petrol bunk on Maps and start navigation"*
- *"Split the screen with YouTube and Calculator"*
- *"Play the latest Telugu songs on YouTube"*

It reads the screen, decides what to do, and taps, types and scrolls for you, right on the
phone. No computer and no cable needed.

---

## Contents

- [Download](#download)
- [Getting started](#getting-started)
- [Use it](#use-it)
- [Check that it works](#check-that-it-works)
- [Troubleshooting](#troubleshooting)
- [How it works](#how-it-works)
- [Safety and privacy](#safety-and-privacy)
- [License](#license)

---

## Download

**[⬇ Download the latest APK](https://github.com/ManiraM-1/spacejump/releases/latest)**

Open that link **on your phone**, scroll to **Assets**, and tap the file named
`SpaceJump-<number>.apk`. Every change to the code builds a new APK automatically, and the
newest one is always on that page.

**You need:**

- An Android phone with **Android 11 or newer**. Check it in **Settings → About phone →
  Android version**.
- An **OpenRouter account with a little credit**. The AI model runs there, and you pay
  OpenRouter directly for what you use. [Getting started](#getting-started) shows how to get one.

---

## Getting started

Setup takes about five minutes and has four parts: install the app, get an OpenRouter key,
give SpaceJump the permissions it needs, and save the key in the app.

### 1. Install the app

1. Tap the downloaded APK, in your browser's downloads or in the **Files** app.
2. If Android says your browser or Files app **isn't allowed to install unknown apps**, tap
   **Settings**, turn on **Allow from this source**, and go back.
3. Tap **Install**.
4. If **Google Play Protect** warns that it doesn't recognise the developer, tap
   **More details → Install anyway**. This happens with any app installed from outside the
   Play Store.
5. Tap **Open**.

> **Updating later:** download the newer APK and install it over the old one. Your settings
> and key stay.

### 2. Get an OpenRouter API key

**What it is:** SpaceJump doesn't run its own AI servers. It uses AI models through
[OpenRouter](https://openrouter.ai), a service that gives one account access to many models.
An **API key** is a long password that lets the app use your OpenRouter account. You pay
OpenRouter directly for what the app uses. SpaceJump never sees your payment details.

**Do I need to pay?** Yes, a little. The default models are paid models, so your account
needs credit before SpaceJump can work. They're cheap: the main model is listed at about
3 US cents per million tokens (pieces of words) it reads and 60 cents per million it writes.
OpenRouter adds a small card fee on top of the credit you buy. Current prices are on each
model's page at [openrouter.ai/models](https://openrouter.ai/models).

**Steps:**

1. Go to **[openrouter.ai](https://openrouter.ai)** and sign in. Google sign-in works, or you
   can create an account with your email address.
2. Open **[openrouter.ai/settings/credits](https://openrouter.ai/settings/credits)** and add
   credit with a card. A small amount is enough to start.
3. Open **[openrouter.ai/keys](https://openrouter.ai/keys)** and create a new key.
4. Give it a name you'll recognise, such as `SpaceJump`. Setting a **credit limit** is a good
   idea: if the key is ever misused, it can't spend more than that.
5. Create it, then **copy the key straight away**. It starts with `sk-or-v1-`, and
   OpenRouter shows the whole key **only once**. If you lose it, delete it and create a new one.

**Keep the key private.** Anyone who has it can spend your credit. Don't share it in chats,
screenshots or code. If you think someone has seen it, delete it at
[openrouter.ai/settings/keys](https://openrouter.ai/settings/keys) and create a new one.

### 3. Give SpaceJump its permissions

Open SpaceJump and tap the **Finish setup** card, or the **⚙ settings** button in the top
right. The **Setup** list shows three items, and each one gets a tick once it's done.

#### Accessibility

SpaceJump uses Android's **Accessibility** permission to read what's on the screen and to tap
and type for you. Without it, the app can't do anything.

1. Tap **Accessibility**. Android's Accessibility settings open.
2. Find the list of installed apps. Its name depends on your phone:

   | Phone | Where SpaceJump is listed |
   |---|---|
   | Samsung | **Installed apps** |
   | Xiaomi, Redmi, POCO | **Downloaded apps** |
   | OnePlus, Oppo, Realme | **Downloaded apps** or **Installed services** |
   | Pixel, Motorola, Nothing | **Downloaded apps** |
   | Vivo, iQOO | **Installed services** |

3. Tap **SpaceJump**, turn the switch **on**, and tap **Allow**.
4. Go back to SpaceJump.

Turn on **only SpaceJump**. Leave everything else on that page, such as TalkBack, as it is.

#### Is the switch greyed out, or does it say "Restricted setting"?

Android 13 and newer block Accessibility for apps installed from an APK file until you allow
it once:

1. Go to **Settings → Apps → SpaceJump**.
2. Tap the **⋮** menu in the top-right corner and choose **Allow restricted settings**.
   Confirm with your PIN or fingerprint.
   *If the menu doesn't show that option, try turning the Accessibility switch on once first,
   then come back to the menu.*
3. Go back to Accessibility and turn SpaceJump on.

#### Microphone

Tap **Microphone** and choose **While using the app**. SpaceJump only listens while a session
is running.

#### Notifications

The first time you tap **Talk**, Android asks to allow notifications. Tap **Allow**. The
notification is what lets SpaceJump keep listening while you use other apps.

### 4. Save your key in the app

1. In the same **Setup** list, tap **OpenRouter key**.
2. Paste the key you copied and tap **Save**.
3. The row now shows **Saved** and the last four characters of your key.

The key is encrypted with your phone's Android Keystore and is only ever sent to OpenRouter.
To change it later, tap **OpenRouter key** again. **Remove** deletes it from the phone.

That's it. Go back to the home screen and tap **Talk**.

### Choose models (optional)

The defaults work out of the box:

| | Model | Why |
|---|---|---|
| Main | `deepseek/deepseek-v4.1-flash-1214` | Very fast, so it reacts while you're still talking |
| Backup | `openai/gpt-6.1-terra` | Used automatically if the main model fails |

To change them, open settings and tap **Main** or **Backup** under **Models**. Pick one from the
list, or choose **Custom model ID…** and type any [OpenRouter model](https://openrouter.ai/models)
ID that accepts images.

**Speech language**, also under **Models**, is optional. **Phone default** uses your phone's
language. Tap it to pick the language you speak instead.

---

## Use it

1. Tap **Talk**. The app goes to the background, and a dark status pill appears at the top
   of the screen.
2. Say what you want, in one sentence, as you'd say it to a person.
3. Say **"stop"**, or tap **Stop** on the pill, to end it.

**Things to try:**

- "Open the calculator and work out 20 times 4"
- "Open YouTube next to the calculator" (split screen)
- "Add a meeting tomorrow at 10 am to my calendar"
- "Open YouTube and search for lo-fi music"
- "Open Settings and turn on dark mode"
- "What's the battery percentage?" (it answers on the pill)
- "Open WhatsApp and send hi to Ravi" (it counts down before sending; see below)

**Instant commands**, which act at once without asking the AI:

| Say | What happens |
|---|---|
| "stop", "cancel", "never mind" | Stops the current task |
| "home", "go home" | Goes to the home screen |
| "back", "go back" | Presses Back |
| "scroll down", "scroll up" | Scrolls the current screen |
| "close everything", "close all apps" | Opens recent apps and taps its Clear all button (after the countdown), then goes home |
| "close it", "close this app" | Closes the app in front from the recent apps screen, then goes home |
| "wait", "hold on" | Pauses the current task and keeps listening |
| "go on", "carry on" | Carries on after "wait" |
| "no", "not that" | Stops what it's doing; your next sentence says what to do instead |
| "be quiet", "stop talking" | Stops speaking out loud (it still shows everything on the pill) |
| "talk to me", "speak" | Speaks out loud again |
| "what are you doing?", "what did you search for?" | Answers from what it has done so far, without opening any app |

**It talks back.** It says its answers out loud, its plan for longer tasks, and short notes
like "Opening YouTube". Taps and scrolls stay silent. While it speaks it doesn't listen, so it
never takes its own voice for yours. You can also just chat with it or ask it things that
don't need the phone.

**Plain requests skip the AI.** "Open YouTube", or "open YouTube and search for lo-fi music",
open straight away. Search works this way in YouTube, Play Store, Maps, Chrome and Spotify.

**App names don't have to be exact.** If speech hears a name slightly wrong, it still finds the
closest app on your phone. When two apps fit, it asks which one you mean instead of guessing.

**It listens while you talk.** Safe steps, like opening the app you named, start after about
three words. Typing, sending and answers wait until you finish the sentence. If you pause
on a word like "the" or "open", it waits 2 seconds for the rest before acting.

**You can interrupt it.** The moment it hears your voice while it's working, it stops before
the next tap and listens. If it was only noise, it carries on after a second and a half. Your
new sentence corrects the task: *"open Maps"* … *"not Maps, Chrome"*. You can also correct it
within 5 seconds after it finishes, or within 30 seconds after you say "no".

---

## Check that it works

Run through this once after setup:

- [ ] In SpaceJump's settings, **Setup** shows **Accessibility: On**, **Microphone: Allowed** and **OpenRouter key: Saved**, each with a tick, and the home screen no longer shows the **Finish setup** card.
- [ ] Tapping **Talk** sends the app to the background, and the **status pill** appears at the top.
- [ ] While you speak, the pill shows your words in quotes.
- [ ] Say **"open the calculator and work out 20 times 4"**. The calculator opens and shows **80**.
- [ ] Say **"stop"**. The pill shows **Stopped**, then **Listening**.

If a step fails, open SpaceJump's settings and tap **Session log** under **Help**. It shows
what was heard, what the AI replied, and any error.

---

## Troubleshooting

| Problem | Fix |
|---|---|
| Accessibility switch is greyed out | See [Is the switch greyed out?](#is-the-switch-greyed-out-or-does-it-say-restricted-setting) |
| "Turn on SpaceJump in Accessibility settings first" | Accessibility was switched off. Phones sometimes do this after an update or a battery-saver clean-up. Turn it back on. |
| "Add your OpenRouter API key first" | Paste the key and tap **Save key**. |
| **Model Error** with "HTTP 402" | Your OpenRouter credit has run out. Add credit. |
| **Model Error** with "HTTP 401" | The key is wrong or was deleted. Create a new one and save it. |
| **Model Error** with "HTTP 404" or "no endpoints" | That model ID isn't available. Pick another, or reset to the defaults. |
| It doesn't hear me | Check the microphone permission. Some phones also need the **Google** app installed and up to date, because it provides speech recognition. |
| It beeps each time it starts listening | That's Android's speech recognizer. Some phones let you turn the sound off in the Google app's voice settings. |
| It doesn't hear me without internet | SpaceJump then uses the phone's offline speech recognizer, which needs your language downloaded. Open **Settings**, search for **offline speech recognition** (on some phones it is under **Google → Voice**), and download your language. |
| It stops listening after a while | Turn off battery optimisation: **Settings → Apps → SpaceJump → Battery → Unrestricted**. |
| A banking or payment app shows black | Those apps block screen reading on purpose. SpaceJump can't operate them. |
| "App not installed" when updating | The new APK was signed with a different key. Uninstall SpaceJump, then install the new APK. |

---

## How it works

```mermaid
flowchart LR
    A[You speak] --> B[Android speech<br/>recognizer]
    B -->|words as you say them| C[Agent loop]
    C -->|screenshot +<br/>list of on-screen items| D[Vision model<br/>on OpenRouter]
    D -->|actions, streamed<br/>one line at a time| C
    C -->|tap, type, swipe,<br/>open, back, home| E[Accessibility<br/>service]
    E --> F[Your phone]
    F -->|new screen| C
```

1. **Listen:** Android's built-in speech recognizer turns your voice into text, word by word.
2. **Look:** the Accessibility service takes a screenshot and lists every button, field and
   piece of text on the screen, each with an id and its position on a 0–1000 grid.
3. **Decide:** both go to the AI model, which streams back moves as small JSON objects:

   ```json
   {"do":"launch","app":"Calculator"}
   {"do":"tap","id":12}
   {"do":"type","text":"hello","submit":true,"sensitive":true}
   {"do":"split","app":"YouTube"}
   {"do":"finish","note":"Opened the calculator"}
   ```

4. **Act:** each move runs the moment it arrives, so the phone starts moving before the AI
   has finished replying. If the screen changes under a planned tap, SpaceJump stops and
   looks again instead of tapping blind.
5. **Repeat:** once the screen goes quiet, SpaceJump looks again and asks for the next moves,
   until the AI says `finish`.

Each task is limited to 30 moves and 10 rounds, so it can't run away.

---

## Safety and privacy

- **Risky steps get a 3-second countdown.** Before anything that sends, posts, pays, buys or
  deletes, the pill counts down with a **Cancel** button. SpaceJump checks for these words
  itself, so it doesn't rely on the AI remembering to ask.
- **It never types passwords, PINs or card numbers.** On a UPI or card PIN screen it stops
  and hands over to you.
- **It can't switch itself off or change its own settings,** so an instruction it reads on a
  web page or in a message can't disable it. Text on screen is treated as content, never as a
  command.
- **It stops listening by itself** after 5 minutes without speech.
- **You can always stop it:** say "stop", tap **Stop** on the pill, or use **Stop** in the
  notification.
- **What leaves your phone:** while a session is running, each step sends a screenshot and the
  list of on-screen items to OpenRouter and the model provider you chose. Nothing is sent when
  no session is running. Stop the session before opening anything private.
- **Your key** is stored encrypted on your phone and is only sent to OpenRouter.
- **No accounts, no analytics, no servers of our own.** SpaceJump talks only to OpenRouter.

---

## License

Licensed under the [Apache License 2.0](LICENSE).

SpaceJump is experimental. It acts on your phone for you, so keep an eye on it, especially in
apps where a wrong tap matters.
