/** The fonts a brand can use, for showing it. Downloaded once during the build. */

import {
  DM_Sans,
  Inter,
  Lora,
  Nunito,
  Playfair_Display,
  Poppins,
  Source_Serif_4,
  Space_Grotesk,
} from "next/font/google";

// Not preloaded: the browser fetches only the one that is shown.
const inter = Inter({ subsets: ["latin"], preload: false });
const dmSans = DM_Sans({ subsets: ["latin"], preload: false });
const nunito = Nunito({ subsets: ["latin"], preload: false });
const poppins = Poppins({ subsets: ["latin"], weight: ["400", "600"], preload: false });
const spaceGrotesk = Space_Grotesk({ subsets: ["latin"], preload: false });
const lora = Lora({ subsets: ["latin"], preload: false });
const playfair = Playfair_Display({ subsets: ["latin"], preload: false });
const sourceSerif = Source_Serif_4({ subsets: ["latin"], preload: false });

export const brandFonts: Record<string, string> = {
  Inter: inter.style.fontFamily,
  "DM Sans": dmSans.style.fontFamily,
  Nunito: nunito.style.fontFamily,
  Poppins: poppins.style.fontFamily,
  "Space Grotesk": spaceGrotesk.style.fontFamily,
  Lora: lora.style.fontFamily,
  "Playfair Display": playfair.style.fontFamily,
  "Source Serif 4": sourceSerif.style.fontFamily,
};
