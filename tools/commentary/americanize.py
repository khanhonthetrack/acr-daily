"""The lead's lines in American English (the user, 30 Nov 2026: the lead is en-US Davis HD, "reword"): applied once to
tools/commentary/en/*.txt, lead groups only (the analyst, Sonia HD, stays British). Kept for the record of what changed."""
import os
import re

D = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'en')
SWAP = {
    "Hello and welcome! Grab a cuppa, because the daily is under way.": "Hello and welcome! Grab a coffee, because the daily is underway.",
    "Hello, and welcome to the stage. It's going to be a cracker, I can feel it.": "Hello, and welcome to the stage. It's going to be a good one, I can feel it.",
    "Good to see you. Welcome to ACR Daily, where heroes are made and hedges are rearranged.": "Good to see you. Welcome to ACR Daily, where heroes are made and ditches get visitors.",
    "Hello and welcome. Today's stage is a proper test, so let's see who passes it.": "Hello and welcome. Today's stage is a real test, so let's see who passes it.",
    "Hello, and welcome to ACR Daily. Lovely day for it. Well, lovely day for somebody.": "Hello, and welcome to ACR Daily. Beautiful day for it. Well, a beautiful day for somebody.",
    "Welcome to ACR Daily. One stage, one run, one leaderboard. Simple. Brutal. Brilliant.": "Welcome to ACR Daily. One stage, one run, one leaderboard. Simple. Brutal. Awesome.",
    "Hello and welcome to ACR Daily TV. Kettle on, feet up, let's watch some rallying.": "Hello and welcome to ACR Daily TV. Feet up, snacks out, let's watch some rally.",
    "Welcome to the frozen forests of Sweden. Proper winter rallying.": "Welcome to the frozen forests of Sweden. Real winter rally.",
    "We're in Sweden. Studded tyres, frosty air and flat out through the trees.": "We're in Sweden. Studded tires, frosty air and flat out through the trees.",
    "Welcome to the Welsh forests. Classic British rallying, and probably a bit damp.": "Welcome to the Welsh forests. Classic British rally, and probably a little damp.",
    "Proper British rallying today in the forests of Wales. You can almost smell the pine.": "Old-school British rally today in the forests of Wales. You can almost smell the pine.",
    "The Welsh forests. Narrow, quick and slippery. Lovely stuff.": "The Welsh forests. Narrow, quick and slippery. Great stuff.",
    "Welcome to Greece. It's a proper test of car and driver, and probably the tyres as well.": "Welcome to Greece. It's a real test of car and driver, and probably the tires as well.",
    "Welcome to Alsace. Tight lanes, quick sweepers and a few nasty kerbs.": "Welcome to Alsace. Tight lanes, quick sweepers and a few nasty curbs.",
    "We're in Alsace. Lovely countryside, very little room. Hit a kerb and you're done.": "We're in Alsace. Beautiful countryside, very little room. Hit a curb and you're done.",
    "The Alsace stages. Narrow roads through the forests and vineyards, absolutely ace.": "The Alsace stages. Narrow roads through the forests and vineyards. Absolutely awesome.",
    "Welcome to Alsace, where precision is everything and the hedges are unforgiving.": "Welcome to Alsace, where precision is everything and the walls are unforgiving.",
    "It's London! Barriers, kerbs and a few rather famous buildings.": "It's London! Barriers, curbs and a few pretty famous buildings.",
    "We're in the Portuguese hills. Proper rally country.": "We're in the Portuguese hills. True rally country.",
    "A cracking stage today. Fast, technical and full of surprises.": "A great stage today. Fast, technical and full of surprises.",
    "A proper rally stage today. There's no hiding on these roads.": "A real rally stage today. There's no hiding on these roads.",
    "A lovely stage for the daily. Short enough to attack, long enough to go wrong.": "A great stage for the daily. Short enough to attack, long enough to go wrong.",
    "Sat at the start line. Every second from here counts.": "Sitting at the start line. Every second from here counts.",
    "Sat on the start line. Everything they've got goes into the next few minutes.": "Sitting on the start line. Everything they've got goes into the next few minutes.",
    "A lovely launch, and away they go.": "A beautiful launch, and away they go.",
    "And there's the start! Brilliant.": "And there's the start! Beautiful.",
    "Off the line, and that's a cracking getaway.": "Off the line, and that's a great getaway.",
    "We're at halfway. The tyres are warm, now it's time to push.": "We're at halfway. The tires are warm, now it's time to push.",
    "Into the last kilometre!": "Into the last kilometer!",
    "The final kilometre now. Don't throw it away here!": "The final kilometer now. Don't throw it away here!",
    "Last kilometre! Hold it together!": "Last kilometer! Hold it together!",
    "Final kilometre! Squeaky bum time!": "Final kilometer! Gut-check time!",
    "Last kilometre, and this run is still on!": "Last kilometer, and this run is still on!",
    "The last kilometre. All or nothing now.": "The last kilometer. All or nothing now.",
    "Home straight! Well, home kilometre.": "Home stretch! Well, home kilometer.",
    "Into the final kilometre, and it's all to play for.": "Into the final kilometer, and it's all on the line.",
    "Final kilometre! This is where daily runs are made or broken.": "Final kilometer! This is where daily runs are made or broken.",
    "Last part of the stage. Can they keep it tidy?": "Last part of the stage. Can they keep it clean?",
    "Into the closing metres. Come on!": "Into the closing meters. Come on!",
    "Look at this! Proper pace!": "Look at this! Serious pace!",
    "Pinned! Absolutely pinned!": "Pinned! Absolutely pinned to the floor!",
    "That is properly quick. Hold on!": "That is seriously quick. Hold on!",
    "This is mega speed!": "This is huge speed!",
    "That is rapid! Absolutely rapid!": "That is fast! Ridiculously fast!",
    "Throttle buried in the carpet!": "Throttle buried in the floor!",
    "Off the ground! Lovely!": "Off the ground! Beautiful!",
    "Airborne! Brilliant!": "Airborne! Awesome!",
    "Mega jump!": "Massive jump!",
    "Off the ground, and a lovely landing.": "Off the ground, and a beautiful landing.",
    "That's air time! Brilliant!": "That's air time! Awesome!",
    "Hard on the anchors!": "Hard on the brakes!",
    "Into a slow hairpin. Neat and tidy.": "Into a slow hairpin. Nice and clean.",
    "Just ahead at the split! Lovely!": "Just ahead at the split! Beautiful!",
    "A few tenths up at the split. This is a proper run!": "A few tenths up at the split. This is a real run!",
    "Tenths down at the split. This is a proper fight!": "Tenths down at the split. This is a real fight!",
    "Nip and tuck at the split, just behind!": "Neck and neck at the split, just behind!",
    "Miles off the pace at the split. Oh dear.": "Miles off the pace at the split. Oh boy.",
    "Oh dear, that didn't look tidy!": "Oh boy, that didn't look clean!",
    "That's a scruffy bit! Time gone!": "That's a messy section! Time gone!",
    "Yikes! That was a proper moment!": "Yikes! That was a real moment!",
    "Oh dear! The run is unravelling!": "Oh no! The run is unraveling!",
    "Ooh, ragged! Very ragged!": "Ooh, wild! Very wild!",
    "That was a hairy moment!": "That was a scary moment!",
    "Oof! That's a heavy one!": "Oof! That's a big one!",
    "Oh dear, that was a big hit!": "Oh man, that was a big hit!",
    "Big impact there! Oh dear!": "Big impact there! Oh no!",
    "Crash! Oh dear!": "Crash! Oh no!",
    "That's a proper thump! Oh!": "That's a real thump! Oh!",
    "Stopped! Oh dear!": "Stopped! Oh no!",
    "Oh dear, they're stuck!": "Oh no, they're stuck!",
    "Oh dear, oh dear. Stopped.": "Oh no, no, no. Stopped.",
    "Oh dear! The car's not moving!": "Oh man! The car's not moving!",
    "Still stationary. Oh dear.": "Still stationary. Oh boy.",
    "Gone from the stage. Oh dear.": "Gone from the stage. Oh no.",
    "It's a new fastest time! Absolutely mega!": "It's a new fastest time! Absolutely huge!",
    "On the podium for today! Lovely run!": "On the podium for today! Great run!",
    "That's a cracking run! Into the top three!": "That's a great run! Into the top three!",
    "Inside the top ten! Tidy run.": "Inside the top ten! Clean run.",
    "Over the line. A tidy enough run.": "Over the line. A clean enough run.",
    "A quiet moment on the stage. Time for a cup of tea.": "A quiet moment on the stage. Time for a coffee.",
    "Here's where we are today. A cracking bit of road.": "Here's where we are today. A great piece of road.",
    "Lovely and smooth through that section.": "Nice and smooth through that section.",
    "That's tidy driving.": "That's clean driving.",
    "Lovely car control there.": "Great car control there.",
    "That's a lovely bit of driving.": "That's some beautiful driving.",
    "Neat and tidy through the twisty stuff.": "Neat and clean through the twisty stuff.",
    "Lovely bit of opposite lock there.": "Nice bit of opposite lock there.",
    "Lovely balance through that bend.": "Great balance through that bend.",
    "Proper rally driving, this.": "This is real rally driving.",
    "They're not wasting a single metre.": "They're not wasting a single meter.",
    "Lovely and committed through the quick stuff.": "Nice and committed through the quick stuff.",
    "Lovely clean exit from that corner.": "Beautiful clean exit from that corner.",
    "That's proper commitment through the fast stuff.": "That's serious commitment through the fast stuff.",
    "Lovely brake, turn, and power.": "Beautiful. Brake, turn, and power.",
    "Lovely through that one. Really lovely.": "Beautiful through that one. Really beautiful.",
    "Lovely commitment over that crest.": "Big commitment over that crest.",
    "Lovely footwork, I'd imagine, on the pedals there.": "Some fancy footwork on the pedals there, I'd imagine.",
    "Lovely rotation into the hairpin.": "Great rotation into the hairpin.",
    "A lovely, loose bit of driving there.": "A nice, loose piece of driving there.",
    "Lovely flowing rhythm through the woods.": "Great flowing rhythm through the woods.",
    "That's a nice tidy exit.": "That's a nice clean exit.",
    "A blur of colour through the trees.": "A blur of color through the trees.",
    "That's a lovely bit of car control.": "That's some great car control.",
    "Committed, but controlled. Lovely.": "Committed, but controlled. Beautiful.",
    "Lovely precision on the brakes.": "Great precision on the brakes.",
    "A whisker behind at the split. Squeaky!": "A whisker behind at the split. So tight!",
    "Finished. Not the fastest, but tidy.": "Finished. Not the fastest, but clean.",
}
WORDS = [(r'\bkilometre', 'kilometer'), (r'\bmetres\b', 'meters'), (r'\bmetre\b', 'meter'), (r'\btyres\b', 'tires'),
         (r'\btyre\b', 'tire'), (r'\bcolour\b', 'color'), (r'\brallying\b', 'rallying')]


def main():
    changed = 0
    for name in sorted(os.listdir(D)):
        if not name.endswith('.txt'):
            continue
        p = os.path.join(D, name)
        out, voice = [], None
        for line in open(p, encoding='utf-8').read().split('\n'):
            m = re.match(r'^##\s*\w+\s*\|\s*(\w+)', line)
            if m:
                voice = m.group(1)
            elif voice == 'lead' and line.strip() and not line.startswith('#'):
                new = SWAP.get(line.strip(), line)
                for a, b in WORDS:
                    new = re.sub(a, b, new)
                if new != line:
                    changed += 1
                line = new
            out.append(line)
        with open(p, 'w', encoding='utf-8', newline='\n') as f:
            f.write('\n'.join(out))
    print('changed', changed)


if __name__ == '__main__':
    main()
