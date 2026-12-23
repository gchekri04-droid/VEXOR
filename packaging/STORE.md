# VEXOR in the Microsoft Store

Why: Smart App Control blocks unsigned apps it doesn't know. The Store signs the whole package for free, so every
file inside VEXOR is covered and nobody has to turn Smart App Control off.

## One time
1. Create a free individual developer account at https://storedeveloper.microsoft.com (needs a government ID and a selfie).
   The publisher display name is public.
2. In Partner Center, create a new **MSIX** app and reserve the name.
3. Open **Product identity** and copy the three values into GitHub: **Settings > Secrets and variables > Actions >
   Variables**. They are public values, not secrets.

   | GitHub variable | Partner Center value |
   |---|---|
   | `STORE_NAME` | Package/Identity/Name |
   | `STORE_PUBLISHER` | Package/Identity/Publisher |
   | `STORE_PUBLISHER_NAME` | Package/Properties/PublisherDisplayName |

## Each version
1. Run the **windows app** workflow on `main` and download the **VEXOR-Store** file from the run.
2. Upload the `.msix` inside it to the submission. It is unsigned on purpose.
3. For a private test, choose **Private audience** under visibility before the first publish.
4. After certification, install VEXOR from the Store with Smart App Control on, and test it.

## Answers for the submission
- **Description must begin with:** `VEXOR needs the free Ollama app (ollama.com), a separate product, to answer questions.`
- **Live generative AI:** yes. The description must say answers are written by AI and can be wrong.
  Users report bad answers by saying "report a problem".
- **Why runFullTrust:** VEXOR is a desktop (Win32) Python app that opens the user's apps and folders when asked.
- **Privacy policy:** https://github.com/gchekri04-droid/VEXOR/blob/main/PRIVACY.md

## How the Store version differs
- "Start with Windows" opens Windows' Startup apps page, where VEXOR has a switch. It then opens as a normal window.
- "Install ollama" opens Ollama's website.
- Uninstalling removes notes, reminders and settings.
