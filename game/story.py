"""
story.py  -  Everything anyone says, and everything anyone wrote down.

Scenes are generators:  yield ('say', who, line) | ('ask', [options]) -> index | ('wait', s) | ('fade', to, s)
"""
from .state import WEAPONS, level_cost
from .things import give

C, SO, OS, TO, TH, KA, NA = 'The Cartographer', 'Sopemaru', 'Oshemi', 'Tobaru', 'Three', 'Kaseko', 'Namue'


def say(who, *ls):
    for ln in ls:
        yield ('say', who, ln)


def ask(*o):
    return ('ask', list(o))


# ── pages ───────────────────────────────────────────────────────────────────────────────────
LORE = {
    # the Valley
    'v_stone': ('Cut into the Lantern Stone', 'Sixteen sat down so that the rest could stand up.\n\nMay you be counted low.'),
    'v_camp': ('A Page from the Campfire', "Day the same. She slept again. She talks in it, but not to me.\n\nI have left the bow with the woman who keeps the lamp. I have not told her what the string is made of. She said that it sounds like somebody, and I said all strings do.\n\nIf she walks to the pier by herself this time I will take her. If she doesn't I will carry her back to the fire, as before."),
    'v_shrine': ('Prayer Board, Temple Steps', 'Fifteen went first and it did not hurt him.\nFifteen went first and it did not hurt him.\nFifteen went first and it did not hurt him.\n\n(The same sentence, in the same hand, down the whole board. The last one is unfinished.)'),
    'v_grave': ('A Marker with No Grave', 'HERE STOOD THE LAST PINE.\nIt was counted at eleven. It is still here. It is only dark.\nPlease do not cut it.'),
    'v_order': ('Order of the Keepers, First Leaf', "When the sun went black there was not light enough for everyone. This was measured. It was not an opinion.\n\nShared out evenly, it would leave each of us a dim grey thing, neither alive nor otherwise. So we resolved it would NOT be shared evenly. Some would be wholly lit. Some would be wholly dark. And they would be arranged so carefully, each beside each, that seen from far enough away the land would still look like itself."),
    # Halftone
    'h_welcome': ('Notice at the Landing', "HALFTONE is an EVEN town.\n\nLit houses may not lend to dark houses. Dark houses may not knock.\nChildren who have been counted differently may wave to each other from the crossing between the second bell and the third.\n\nBy order. Eight."),
    'h_school': ('Slate from the Schoolroom', "HIGH numbers go dark FIRST.\nLOW numbers go dark LAST.\n\nMy number is 6. Haru is 9. Haru sat next to me until Tuesday.\n\n(In another hand:) Good. Now write it without the last line."),
    'h_dam': ('Written on a Kennel Door', "They count people. Nobody counted the dogs. When the houses went dark the dogs stayed where they were and waited to be let in.\n\nShe took them. All of them. She was only somebody's old bitch with bad hips. She doesn't have bad hips now."),
    'h_even': ('Judgment of the Eighth Seat', "The plaintiff says her husband is dark and she is lit and she would sooner be half of each. The court has considered this.\n\nHalf of each is not a state the law recognises. A thing is on or it is off. The appearance of a half is produced by putting an on beside an off.\n\nThe court will demonstrate."),
    'h_room': ('A Drawing, Pinned Low on the Wall', "Three people in charcoal. The tall one has a hat and a long stick. The middle one has a mouth wide open: singing, or maybe a yawn. The small one is only an outline. Nobody has coloured it in.\n\nUnderneath, in letters that lean on one another: ME PAPA MAMA.\n\nYou know which floorboard creaks before you step on it."),
    'h_oshemi': ("Scratched on a Lamp Post", "O. lit this one\nS. was supposed to hold the ladder\nS. was looking at O."),
    # the Drafting House
    'd_method': ('On Method', "Let every place in the land have a number from nought to fifteen. Let the numbers be scattered, so that no neighbour is near its neighbour in rank.\n\nNow ask how much light there is. If the light is above your number, you are lit. If it is not, you are dark. It is as simple as standing in water.\n\nAs the light fails, the highest go first. The last place lit in all the world will be the place marked nought."),
    'd_table': ('Rule for Laying the Table', "Begin at a corner with nought. Its companion, ONE, sits two chairs across and two chairs down.\n\nThis holds for every even guest. Find the even number: the odd one above it is always two across and two down, and if you run off the table, come back on at the other side.\n\nThus nobody sits beside the person they will follow."),
    'd_back': ('Pencilled Beside the Long Corridor', "He drew this hall himself and it is WRONG, it goes nowhere, I walked it for an hour.\n\nThen I dropped my lamp and backed away from the fire and my heel found the stair.\n\nIt only goes nowhere if you look where you are going."),
    'd_dark': ('Correction Slip', "Sheet 40 shows a door in the north wall. There is no door in the north wall.\nI went with a lantern and checked.\nI went with TWO lanterns and checked."),
    'd_red': ('Struck Out', "SEAT ELEVEN objected. SEAT ELEVEN said the figures for the fifth, sixth and seventh minutes had been ---------- and that everyone at the table ---- --.\n\nThere is no seat eleven. There has never been a seat eleven. He kept the job of striking things out. He was very thorough. He started with his own name."),
    'd_zero': ('The Order, Clean Copy', "Now the ink is off it you can read the bottom line.\n\n  FIFTEEN .... Basaru, who keeps the door\n  EIGHT ...... the Magistrate\n  FOUR ....... Nagai\n  THREE ...... Sen\n  TWO ........ myself\n  ONE ........ Namue, my wife\n  NOUGHT ..... Iri. Our daughter. She is six. She will be last.\n\nIt is the same hand that drew your map."),
    'd_seven': ('Observatory Slip', "Length of the darkness, computed: SEVEN MINUTES.\n\nLength of the darkness, observed: we stopped it in the FOURTH.\n\n(Someone has drawn a small box around the word 'stopped'.)"),
    # the Overlit
    'o_first': ('Written in Black on White', "This is where it goes.\n\nWe thought it was spent, the light we took from them. It isn't spent. It's HERE, all of it, stacked up like plates. Nobody can use it. You can't see your hand. You can't see anything but what is in the way."),
    'o_shadow': ('How to Cross', "Nothing here will hold you up except shade. Shade holds. I don't know why. I think it's the only thing here that belongs to somebody.\n\nTurn the pole. Let its shadow fall where you want to go. Walk on it."),
    'o_after': ('Advice, Repeated Around a Cup', 'they are not people they are what your eye kept of people / do not look away / they are not people they are what your eye kept of people / do not look away'),
    'o_nagai': ('From Nagai, Who Was Four', "I asked for a little more than my share. That's all. Everyone was asking.\n\nWhen there is too much light on you, you don't get brighter. You get thinner. The only part of me I can still find is the part on the floor."),
    # the Under
    'u_names': ('The Wall of Names', "Nobody is dead. We are told this. They are only dark.\n\nSo they are not entitled to graves, and we have written them here instead, below the waterline, where it will not upset anyone."),
    'u_who1': ('Beside a Dark Seat', "MIKORI sat here. She was nine. She counted the drips to get to sleep and told everyone the number."),
    'u_who2': ('Tucked in a Net', "Jobe mended this. He never finished anything else, but he finished nets. If you ever need him, ask at the seat that smells of tar."),
    'u_who3': ('Cut with a Knife', "Old SETSU would not go down by herself, so the whole street walked with her as far as the grate, singing. It was a stupid song. The one about the frog."),
    'u_kaseko': ('Pages Dropped from Above', "The error of the Order isn't that it rounds. Everything rounds. The error is that it THROWS AWAY WHAT'S LEFT OVER.\n\nTake a person. Call them dark. Fine: but they weren't wholly dark. They had some light in them. Where does it go? The Order says: nowhere. Ignore it.\n\nI say: hand it on. To the next, and the ones below. Seven parts, three, five and one. Sixteen in all. Do that all the way down and no one has to be anyone's darkness. You get a picture made of people passing something along."),
    'u_namue': ("The Doorward's Report", "She would not sit. She said she was One, and One could wait until there was no light at all, and there WAS light, she could see it, it was coming back round the edge.\n\nThe husband held her hands. He was crying. He was also counting.\n\nShe screamed for the length of it. He has kept the scream. He says it would be a waste."),
    # the Count
    'c_minute': ('Keeper of the Count, Last Entry', "It is the fourth minute. It has been the fourth minute for one hundred years. I wind it. I oil it. The little sun goes behind the little moon and stops, and I write down FOURTH.\n\nLast night I took the brake off. Only to clean it. The little moon went on. The little sun came out the other side.\n\nI put the brake back. I have not told anyone. Who would I tell? They were all dark by then and it was for THIS."),
    'c_brake': ('Engraved on the Brake', "WHILE THE ORDER HOLDS, NOTHING MOVES.\n\nA picture must keep still."),
    'c_letter': ('Not Sent', "Namue,\n\nI knew in the fifth minute. I did the sum again on my cuff. I had only to stand up and say it.\n\nThere were fourteen people in the dark by then. If I was wrong, I was wrong. If I was right, I had done it to them for nothing. I found I could not afford to be right.\n\nSo I have kept the sky shut. Every day I keep it shut is a day it might still have been necessary.\n\nShe asks where you are. I tell her you are singing."),
    # after
    'z_iri': ('On the Last Lantern', "I scratched this so I'd find it if I forgot again.\n\nYour name is Iri. You have walked to the pier forty-one times. Every time he asks you and every time you say you want to go home, and he takes you back to the fire and you sleep and it's gone.\n\nDON'T SAY YOU WANT TO GO HOME."),
    'z_remainder': ('In Kaseko\'s Hand, on Your Own Sleeve', "Seven to the one who faces where you're going.\nThree to the one behind you and below.\nFive to the one straight down.\nOne to the one who is furthest ahead and lowest.\n\nThat's sixteen. That's everybody."),
}


# whose voice reads it out: the hand that wrote it.  Everything else, she reads to you.
READS = {'v_camp': C, 'd_method': C, 'd_table': C, 'd_zero': C, 'd_seven': C, 'c_minute': C, 'c_brake': C, 'c_letter': C, 'v_order': C, 'h_even': 'The Magistrate', 'o_nagai': 'The Long Shadow', 'u_kaseko': KA, 'z_remainder': KA,
         'z_iri': 'Iri', 'h_school': 'Iri', 'v_shrine': 'Basaru', 'd_red': 'The Redactor', 'h_oshemi': OS}


# ── the Valley ──────────────────────────────────────────────────────────────────────────────
def oshemi(g):
    st = g.st
    if st.has('pair_ending'):
        yield from say(OS, 'We are the colour of dishwater, the two of us. Look at us.', "I haven't been this happy in a hundred years.")
        return
    if not st.has('met_oshemi'):
        st.set('met_oshemi')
        yield from say(OS, "Oh! You're lit. Don't stand in the doorway, you'll let it out.", "I'm Oshemi. I do the lamps. I did the lamps. There's the one left now and it's cold, and it's behind HIM.",
                       'Basaru. The Doorward. He went dark first, you know, to show everyone it was all right. He has been showing them ever since.')
        c = yield ask('Who am I?', 'What happened to the sun?', 'How do I get past him?')
        if c == 0:
            yield from say(OS, "You're a Dither, love. The last one lit. That's what the number on your hand means, that little ring.", "It's nought. You must be somebody's favourite.")
        elif c == 1:
            yield from say(OS, 'The moon got in front of it and stayed. There was only so much light left over, so it was shared out.', "Not evenly. They were very clear about that.")
        else:
            yield from say(OS, 'White flash, turn it with your open hand. Red flash, be elsewhere. Everything in the dark tells you which. It was people, once. It still has manners.')
        yield from say(OS, "Three Stones hold his door shut. They don't wake for iron. They want to be called.")
        if 'doomstring' not in st.weapons:
            yield from say(OS, "The man with the maps left this with me. For when she comes, he said. He wouldn't look at it while he said it.", "It's been under the lamp oil. I had to put a blanket over it, it hums at night. Hold out your hand. No, love, the one you've got.")
            give(g, 'weapon', 'doomstring')
            g.p.draw_weapon('doomstring')
        else:
            yield from say(OS, "You've still got the bow, then. Good. I'd not have liked to mind it again.")
        yield from say(OS, "Draw it at a Stone and let the Stone hear it. Wake even one and come back here. I've something I'd want a person to have earned.")
        g.save()
        g.toast('2: the bow. Hold J (or the right button) to draw, let go to loose.  1: the sword. J cuts, K guards.', 'doomstring', 9)
        return
    if 'trimmer' not in st.weapons and any(st.has(f'stone{i}') for i in range(3)):
        yield from say(OS, "I felt that. All the way up through the step. One of them's awake, isn't it?", "I've had these a hundred years and I've not cut one thing with them. They were only ever for the wicks. Until the last night.", "Take them. You'll do something better with them than was done.")
        give(g, 'weapon', 'trimmer')
        g.save()
        return
    if 'letter_so' in st.items and not st.has('letter1'):
        st.set('letter1')
        st.items.remove('letter_so')
        yield from say(OS, "What's this? ...That's soot. That's a thumb.", '...', "He holds the ladder. He held the ladder. He'd never look at the lamp, he'd just...",
                       "Do you know why I'm still lit? Fifteen of us on this street and I'm still lit? I never asked. I told myself I never knew, so I never asked.", "Give him this. Tell him... no. It's in there. Just give him it.")
        st.items.append('letter_os')
        g.toast("Oshemi's Answer.", 'letter')
        return
    if st.has('letter2') and not st.has('pair_choice'):
        yield from say(OS, "You saw him. You're standing the way people stand when they've got to tell you something.")
        c = yield ask("The light in you is his.", 'He is well. He sends his regards.')
        st.set('pair_choice', 'truth' if c == 0 else 'lie')
        if c == 0:
            yield from say(OS, "Yes.", "Yes, I thought it was somebody's. It's always been a bit warm for me.", "Is there a way to give it back? Not all. I'm not that good. Half. I'd like to give back half.",
                           "There's a man hung upside down in the cistern who used to go on about halves. They hung him up there for it. If you see him, ask.")
        else:
            yield from say(OS, "...That's kind of you. That's a kind thing to say.", 'I shall keep the lamp going, then.')
        return
    if st.has('kaseko_how') and st.flags.get('pair_choice') == 'truth' and not st.has('pair_ending'):
        yield from say(OS, 'You found him? What did he say?')
        yield from say('', 'You tell her. It takes three sentences. It took Kaseko an hour.')
        yield from say(OS, 'Pass on what you cannot use. Well. My mother could have told them THAT.', "I'm going down to the crossroads. I've got my good coat on. Don't fuss.")
        st.set('pair_ending')
        g.save()
        yield ('fade', 1, .8)
        g.area.refresh_people()
        yield ('fade', 0, .8)
        return
    n = st.level
    ls = ['The wick wants trimming. The wick always wants trimming.', 'You smell of outside.', "I used to know what day it was by how much oil I'd got through.",
          "They say 'may you be counted low' like it's a blessing. Somebody still has to be fifteen.", "If you see lamps, you light them. Never mind whose street it is."]
    yield from say(OS, ls[(st.deaths + n) % len(ls)])


def cartographer_pier(g):
    st = g.st
    yield from say(C, 'You came further than the others, Dither.', 'My map ends here. Past this water, the light went under.')
    c = yield ask('Who were the others?', 'Do I know you?', "Let's go.")
    if c == 0:
        yield from say(C, 'They walked down that same path. They stood on that same board. They asked me that.', 'Mind the third step. It is loose.')
    elif c == 1:
        yield from say(C, '...', 'I have one of those faces. It is mostly hat.')
    yield from say(C, 'Get in the boat. Let us go and find where it sank.')
    if not st.has('lantern'):
        yield from say(C, 'Take the lantern. Some things out there are only to be seen with a light. And some only without. I never got that part to fit on the page.')
        st.set('lantern')
        g.snd.play('gift', .8)
        g.toast('Hanging Lantern. G: raise or lower it.', 'ember', 6)


def ferry(g, where):
    """What he says in the boat, wherever you are going."""
    st = g.st
    from . import cutscenes as K
    if where in K.FERRY and not st.has('ferry_' + where):
        st.set('ferry_' + where)
        yield from K.scene(g, lambda c: K.ferry(c, where))
    elif where == 'valley':
        yield from say(C, 'Back to the fire, then.')
    else:
        yield from say(C, 'Sit in the middle. She tips.')


# ── Sopemaru, who keeps a shop in the dark ──────────────────────────────────────────────────
def sopemaru(g):
    st = g.st
    from .menus import shop
    sope = getattr(g.area, 'sope', None)
    if g.p.lantern:
        yield from say(SO, 'Ah... the lamp, please. If you would. It is nothing personal. It goes right through me.')
        return
    if not st.has('met_sope'):
        st.set('met_sope')
        yield from say(SO, 'Good evening! It is always evening, but one likes to say it.', "Sopemaru. I'm dark, as you see. Or as you don't. Please don't be alarmed, I've kept my manners. It takes effort. You have to practise saying 'please' to the wall.",
                       "Most of them forget. You mustn't think badly of them. It isn't hunger, what they have. They see a light and they think it might be THEIRS.")
        c = yield ask('Is it?', 'What do you sell?')
        if c == 0:
            yield from say(SO, '...', "I've never found a polite way to answer that. Would you like to see some string?")
        else:
            yield from say(SO, 'Things people put down when they went dark. I look after them. I charge a little because otherwise nobody believes me.')
        yield from say(SO, "Here. On the house. I've always wanted to say that.")
        give(g, 'clinker', 1)
        if not st.has('met_oshemi') and sope:
            yield from say(SO, "You've only the one thing floating after you. There ought to be two.", "There's a woman up at the temple who keeps a lamp. She's been minding something of yours. It has a string on it, and it isn't happy.")
            c = yield ask('Would you walk me there?', "I'll find it.")
            if c == 0 and sope.lead('temple'):
                yield from say(SO, "I'd be honoured. As far as the steps. After that it's all lamps.", "If something jumps out, I'll ask it not to. You would be surprised how often that works.")
            else:
                yield from say(SO, "Follow the road up. If you get lost, I'm the dark one.")
            return
    if 'letter_os' in st.items:
        st.items.remove('letter_os')
        st.set('letter2')
        yield from say(SO, "It's warm. She's held this. Excuse me, I have to... I'll read it over here.", '...', '...', "She says the third lamp on Tide Street still sticks and nobody told her when I stopped coming. She thought I'd got tired of the ladder.",
                       "I should tell you something, since you've carried this all that way. There wasn't enough. Everyone knew. They came down the street with the list, and I was fourteen and she was fifteen.",
                       "I swapped the cards. It was dark. It wasn't hard. So what she's got in her, that keeps the lamps... I don't want it back. I'd just like her to know why it's a bit warm.")
        c = yield ask('She should hear it from you.', "I'll tell her.", 'Say nothing. Let her keep it.')
        st.set('sope_said', c)
        yield from say(SO, ("I can't go in there. There's a lamp.", 'Would you? Would you really? Do it nicely.', "Yes. Yes, that's what I've been doing. It's a good plan. It's a rotten plan.")[c])
        give(g, 'charm', 'c_thread')
        return
    if st.has('met_oshemi') and not st.has('asked_letter') and st.has('boss_doorward'):
        st.set('asked_letter')
        yield from say(SO, "You've been up at the temple. Is there still a woman there? With the lamps? Does she still hum when she thinks nobody's in?", "Would you take her something? I'd go myself but, well. She keeps the place so nicely lit.")
        give(g, 'item', 'letter_so')
        return
    if st.has('pair_ending'):
        yield from say(SO, "I'm GREY! Look! I've got a hand!", 'Everything is half off. No, I mean it, I can only see half the prices.')
    else:
        ls = ['Mind the light, thank you.', "I had a customer once. That was you.", "If one of them corners you: don't run. Lower what you're holding. Some of them remember what that means.", 'Everything here belonged to somebody. I try to remember who.']
        yield from say(SO, ls[st.deaths % len(ls)])
    if sope:
        if sope.mode in ('lead', 'there'):
            c = yield ask('Lead on.', 'Let me see what you have.', 'I can manage from here.')
            if c == 2:
                yield from say(SO, 'Of course. Mind how you go. I shall just... go.')
                sope.go_home()
            if c != 1:
                return
        elif not st.has('met_oshemi'):
            c = yield ask('Walk with me to the temple.', 'Let me see what you have.')
            if c == 0 and sope.lead('temple'):
                yield from say(SO, "Gladly. Keep me between you and the lamps. No. The other way round.")
                return
        elif not all(st.has(f'stone{i}') for i in range(3)):
            c = yield ask('Show me to a Stone.', 'Let me see what you have.')
            if c == 0 and sope.next():
                yield from say(SO, "The Stones! Yes. I used to eat my lunch by one. Stay close, and I'll have a word with anybody who bothers you.")
                return
    shop(g)


# ── Tobaru, who made the lamps ──────────────────────────────────────────────────────────────
def tobaru(g):
    st = g.st
    from .menus import forge
    if not st.has('met_tobaru'):
        st.set('met_tobaru')
        yield from say(TO, "Stop there. You're walking like someone with a bow. Put it on the bench.", "...Who strung this?", "Never mind. Don't tell me. I made sixteen lamps for sixteen fools and I've tied a rag round my head so I'd not have to look at one again. I can hear yours. It's got no number on it. It just hums.")
        c = yield ask('It says nought.', 'Can you work with it?')
        if c == 0:
            yield from say(TO, "Does it. Then you're six years old. No. Then you WERE.", "Forget I said that. I'm blind, I say all sorts.")
        yield from say(TO, "Bring me clinker and I'll put an edge on whatever you've got. Clinker's what's left when a light burns right down. There's plenty about.")
    elif st.has('boss_mag') and not st.has('tobaru_mag'):
        st.set('tobaru_mag')
        yield from say(TO, "It's gone quiet up at the court. Both halves?", 'I cast that one a double lamp. He asked for it special. One flame, two bowls. I said, that\'s not how flame works. He said, it is now.')
        give(g, 'clinker', 3)
    elif 'lens' in st.items and 'pupil' in st.items and not st.has('tobaru_lens'):
        st.set('tobaru_lens')
        yield from say(TO, "You've got glass on you. Two bits. One's hot and one's cold.", "They go in the Count. The big brass thing up in the works. I built the brake for it. I never asked what it was stopping.", 'I should have asked. You put that on my marker. TOBARU: SHOULD HAVE ASKED.')
        give(g, 'kindling')
    elif st.has('saw_eclipse') and not st.has('tobaru_end'):
        st.set('tobaru_end')
        yield from say(TO, 'Seven minutes.', '...', "I've been blind on purpose for a hundred years and it was SEVEN MINUTES.", "Give me that. Whatever you're holding. I'm going to make it so sharp he hears it coming.")
        give(g, 'clinker', 8)
    forge(g)


# ── Three ───────────────────────────────────────────────────────────────────────────────────
def three_meet(g):
    yield from say(TH, "Zero. There you are. You've grown, or you've got better boots.", "I'm Three. We've met. We've met a LOT. You never remember, it's one of the things I hate about this.",
                   'I walked two hundred people into the dark holding their hands, because I was told it was that or everybody. Then I read what was in this house.')
    c = yield ask('What was in it?', "What do you want?", "Get out of my way.")
    if c == 0:
        yield from say(TH, "The Order only holds while someone's still lit. It needs a last dot. One. That's you. You're not SAVED, you're the nail it all hangs on.")
    elif c == 1:
        yield from say(TH, "For you to go dark. Properly. Not the way you do it, where he picks you up and tucks you in.")
    else:
        yield from say(TH, "You said that last time too. Same voice.")
    yield from say(TH, "If you go out, it ends. I'm sorry. I'm actually sorry. Come on, then.")


def three_spared(g):
    yield from say(TH, "...You put it down.", "Forty-one times and you've never once put it down.", "I can't do it if you're just going to STAND there.")
    c = yield ask("Is there another way?", 'I wanted to hear the rest of it.')
    yield from say(TH, "I don't know. I stopped looking. I was so relieved to have found ONE.", "There's a thing striking out pages at the end of this hall. It got rid of its own name first. The page it's sitting on is yours. Go and read it, and then come and tell me I'm wrong.",
                   "And take this. It's a compass leg. It isn't a sword, it just doesn't know that.")
    give(g, 'weapon', 'needle')
    g.st.set('three_spared')


def three_later(g):
    st = g.st
    if not st.has('knows_name'):
        yield from say(TH, "It's through there. It has a lot of arms and they're all holding a pen.", "I'm not coming in. I've got a name on one of those pages as well.")
    elif st.has('three_name') and not st.has('saw_eclipse'):
        yield from say(TH, "Go on. I'm only sitting down. I haven't sat down since the third minute.")
    elif not st.has('saw_eclipse'):
        st.set('three_name')
        yield from say(TH, "You read it, then. Iri.", "I knew. I thought you'd fight worse if I told you. Then I thought you'd fight better. I didn't know which was meaner.", "The Count's up there. The answer's in it, whatever it is. I'll keep things off your back.")
    else:
        yield from say(TH, "It would've passed.", "I held their HANDS.", "...He'll be on the pier. He's always on the pier. When it goes badly, look left.")
        st.set('three_ally')


# ── Kaseko ──────────────────────────────────────────────────────────────────────────────────
def kaseko(g):
    st = g.st
    if not st.has('met_kaseko'):
        st.set('met_kaseko')
        yield from say(KA, "Ah! You're the right way up. How awful for you.", "Kaseko! Heretic. They hung me by the feet so that whatever I said would come out backwards. It doesn't. I checked.")
        c = yield ask('What did you say?', 'Shall I cut you down?')
        if c == 1:
            yield from say(KA, "Down! Down's where the water is. No, no. I've got all my blood in my thinking end. Leave it.")
        yield from say(KA, "I said: you round a person off to DARK, very well, but there was some light in them. A third. A quarter. What did you do with the change? And they looked at me like I'd asked where the moon goes.",
                       "You don't throw it away. You hand it ON. Seven parts to the next one along. Then three, five and one to the row below. That's all of it. Sixteen. Nobody's thrown out and nobody's thrown in.",
                       'There are four of them sitting about the place who never got up to bite anyone. Have you seen them? Heads down. They are waiting for change.')
        st.set('kaseko_how')
        if 'z_remainder' not in st.lore:
            st.lore.append('z_remainder')
            g.toast('Written on your sleeve. (Tab: Things Read)', 'letter')
        return
    n = sum(st.given.values()) if st.given else 0
    if n and not st.has('kaseko_n'):
        st.set('kaseko_n')
        yield from say(KA, "You've been giving it away! I can hear it. It sounds like someone putting coins down quietly.", 'Mind the amounts. Generosity is lovely but arithmetic is arithmetic.')
        give(g, 'charm', 'c_remainder')
        return
    if remainder_done(st):
        yield from say(KA, "Seven, three, five, one. Oh, you did the SUM.", "When he offers you the two choices, and he will, he's a man of two choices, look at what's left over.")
        return
    yield from say(KA, "Seven where you're going. Three behind and below. Five straight down. One furthest and lowest. Shall I sing it? I'll sing it.", 'It has a frog in it.')


KNEEL = {'k7': ('It faces the way you are going.', 7), 'k3': ('It sits below, and behind you, looking back the way you came.', 3), 'k5': ('It sits as far straight down as there is.', 5), 'k1': ('It is ahead of everyone, in the lowest place. It takes up almost no room.', 1)}


def remainder_done(st):
    return all(st.given.get(k) == v[1] for k, v in KNEEL.items())


def kneeler(g, k):
    st = g.st
    n = st.given.get(k, 0)
    yield from say('', KNEEL[k][0], 'It does not get up. ' + ('Its hands are open.' if n == 0 else f'It is holding {n} ember{"s" if n > 1 else ""}. You can see its face a little.'))
    while True:
        c = yield ask('Give it an ember', 'Take one back', 'Leave it be')
        n = st.given.get(k, 0)
        if c == 0:
            if st.flasks < 1:
                yield from say('', 'You have none left to give. (Rest at a hearth for more.)')
                return
            st.flasks -= 1
            st.given[k] = n + 1
            g.snd.play('lullaby_note', .6, .8 + n * .06)
            g.area.kneel_look(k)
            yield from say('', f'It closes its hands around it. It is holding {n + 1}.')
            if remainder_done(st) and not st.has('remainder'):
                st.set('remainder')
                yield from say('', 'Somewhere below you a man hanging by his feet begins to laugh.')
        elif c == 1:
            if n:
                st.given[k] = n - 1
                st.flasks = min(st.flask_max, st.flasks + 1)
                g.area.kneel_look(k)
                yield from say('', f'It lets you. It is holding {n - 1}.')
        else:
            g.save()
            return


# ── Namue ───────────────────────────────────────────────────────────────────────────────────
def namue_embrace(g):
    st = g.st
    yield from say('', 'You lower what you are holding.', 'She is very cold. She smells of rain on ash, and under that, of the inside of a coat.')
    yield from say(NA, "There. There you are. I had your name in my mouth the whole time and I couldn't get it out past the other thing.", "He took it for a string, didn't he. My voice. He never could throw anything out.", "Don't you let him put you to bed, Iri.")
    c = yield ask("I'll make him open the sky.", 'Come with me.', 'Sing it. The one about the frog.')
    yield from say(NA, ("He knows how. He's only ashamed. It's the worst reason there is and it's the only one he's got.", "I'm the dark bit, love. Somebody has to be stood here for there to be a floor. Go on. Look up when you get there.", '...', )[c])
    if c == 2:
        g.snd.play('lullaby', 1.0)
        yield ('wait', 5.0)
        yield from say(NA, "That's all of it. There was never a second verse. I used to just start again.")
    st.set('namue_kept')
    give(g, 'charm', 'c_comb')


# ── the Count ───────────────────────────────────────────────────────────────────────────────
def eclipse_model(g):
    from . import cutscenes as K
    yield from K.scene(g, K.model)
    g.st.set('saw_eclipse')


# ── the end of the pier ─────────────────────────────────────────────────────────────────────
def carto_before(g):
    st = g.st
    if st.waking:
        yield from say(C, "You remembered. I can see it in how you're standing.", "I laid the fire anyway. I didn't know what else to do with my hands.", 'Shall we? I believe we both know the words.')
        return
    yield from say(C, "You're late. I had the fire laid.", "You've been in my papers.")
    c = yield ask('My name is Iri.', 'Seven minutes.', 'Where is my mother?')
    if c == 0:
        yield from say(C, '...', "Yes. It's a good name. You chose it. You wouldn't stop saying it until we agreed.")
    elif c == 1:
        yield from say(C, 'Six minutes and fifty-one seconds. If we are to be exact.', "I am always exact. You'd be amazed how little it helps.")
    else:
        yield from say(C, 'Below. She is... ' + ('You saw her. You have her comb.' if st.has('namue_kept') else 'You saw her. I can see that you saw her.'))
    yield from say(C, "They got up from that table and lay down in the dark because I showed them a drawing. Fourteen, and then a town, and then all the towns. If the sky opens now it was for nothing. While it's shut, it might have been for something. Do you see?",
                   "You're the last dot. As long as you're lit it's still a picture. So I put you to bed, and you wake up, and you walk down here with your little bow. Forty-one times. You always say you want to go home.")
    c = yield ask('I want to go home.', "I'm not tired.", 'Open the sky, Papa.')
    if c == 0:
        yield from say(C, "There. There, you see? That's all right. Come here. It's late.", '...', "Why aren't you putting it down?")
    elif c == 1:
        yield from say(C, "No. You never were.")
    else:
        yield from say(C, "Don't. Don't call me that and ask me that in the same breath.")
    yield from say(C, 'Then I shall have to carry you.')


def carto_after(g):
    st = g.st
    yield from say(C, "I've run out of ink.", "That's never happened. I didn't think that could happen.")
    if st.has('namue_kept'):
        yield from say(C, 'You hum when you fight. Did you know? It is the one about the frog.')
    yield from say(C, 'Well. You know how it is done. The bow. The string wants to go home too. Loose it straight up and it all lets go: the sky, the Order, everybody.', "Or put the lamp down there by the post, and sit, and it stays. It stays just as it is. I'd stay with you. I'd remember this time. I would tell you every day.")
    opts = ['Loose the arrow. Let it pass.', 'Put down the lamp. Keep the picture.']
    if remainder_done(st):
        opts.append("Hand on what's left.")
    c = yield ask(*opts)
    return c
