from ytm_classical.generator import to_track
from ytm_classical.works import catalogue_ids, same_work, work_id

BRAHMS = "Johannes Brahms"


def wid(title, *artists):
    return work_id(title, list(artists))


# Real titles returned by YouTube Music for "Brahms piano quintet": same work, different
# performers, labels and movements.
BRAHMS_OP34 = [
    ("Piano Quintet in F Minor, Op. 34: I. Allegro non troppo", "Belcea Quartet", BRAHMS),
    ("Brahms: Piano Quintet in F minor, Op. 34: I. Allegro non troppo", "Maurizio Pollini", BRAHMS),
    ("Piano Quintet in F Minor, Op. 34a: I. Allegro non troppo", "Artemis Quartet", BRAHMS),
    ("Brahms: Piano Quintet in F minor, Op. 34 - 2. Andante, un poco adagio", "André Previn", BRAHMS),
    ("Piano Quintet in F Minor, Op. 34: I. Allegro non troppo (Live at Wiener Konzerthaus, 1987)",
     "Alban Berg Quartett", BRAHMS),
    ("Johannes Brahms Piano Quintet in F minor Op. 34 3. Scherzo. Allegro", "Camerata Quartet", BRAHMS),
]


def test_performances_and_movements_of_one_work_match():
    ids = [wid(*x) for x in BRAHMS_OP34]
    assert all(i is not None for i in ids)
    assert all(same_work(ids[0], other) for other in ids[1:])


def test_different_works_by_same_composer_differ():
    quintet = wid(*BRAHMS_OP34[0])
    quartet = wid("Piano Quartet No. 1 in G Minor, Op. 25: IV. Rondo alla zingarese", BRAHMS)
    assert not same_work(quintet, quartet)


def test_numbered_works_without_catalogue():
    s5 = wid("Beethoven: Symphony No. 5 in C Minor: I. Allegro con brio", "Ludwig van Beethoven")
    s6 = wid("Beethoven: Symphony No. 6 in F Major: I. Allegro", "Ludwig van Beethoven")
    s5b = wid("Symphony No. 5: II. Andante con moto", "Some Orchestra", "Ludwig van Beethoven")
    assert not same_work(s5, s6)
    assert same_work(s5, s5b)


def test_catalogue_forms():
    assert catalogue_ids("Piano Sonata No. 14, Op. 27 No. 2") == {"op27/2"}
    assert catalogue_ids("Piano Sonata No. 14, Op. 27/2") == {"op27/2"}
    assert catalogue_ids("Consolation No. 3 in D-Flat Major, S. 172/3") == {"s172/3"}
    assert catalogue_ids("Eine kleine Nachtmusik, KV 525") == catalogue_ids("Serenade, K. 525") == {"k525"}
    assert catalogue_ids("Symphony No. 94, Hob. I:94") == {"hob1-94"}
    assert catalogue_ids("On an Overgrown Path, JW VIII/17") == catalogue_ids("An Overgrown Path, JW 8/17") == {"jw8-17"}
    assert "rv297" in catalogue_ids('The 4 Seasons, Op. 8/4, RV 297, "Winter"')


def test_one_track_per_opus():
    a = wid("Nocturnes, Op. 9: No. 1 in B-Flat Minor", "Frédéric Chopin")
    b = wid("Nocturnes, Op. 9: No. 2 in E-Flat Major", "Frédéric Chopin")
    c = wid("Nocturnes, Op. 27: No. 2 in D-Flat Major", "Frédéric Chopin")
    assert same_work(a, b)
    assert not same_work(b, c)
    # Live run: a label numbered a movement "No. 2"
    s1 = wid("String Sextet No. 1, Op. 18: No. 2, Andante ma moderato", "Music@Menlo", BRAHMS)
    s2 = wid("String Sextet No. 1, Op. 18: I. Allegro ma non troppo", "Belcea Quartet", BRAHMS)
    s3 = wid("String Sextet No. 2 in G Major, Op. 36: I. Allegro non troppo", "Belcea Quartet", BRAHMS)
    assert same_work(s1, s2)
    assert not same_work(s2, s3)


def test_renamed_variants_of_same_piece():
    a = wid("Vivaldi: The Four Seasons, Winter RV 297", "Antonio Vivaldi")
    b = wid('The 4 Seasons, Op. 8/4, RV 297, "Winter"', "St. Mark's Philharmonic Orchestra", "Antonio Vivaldi")
    assert same_work(a, b)
    c = wid("Spiegel im Spiegel", "Arvo Pärt")
    d = wid("Spiegel im Spiegel (Version for Cello and Piano)", "Arvo Pärt")
    assert same_work(c, d)


def test_crossover_without_composer_is_rejected():
    # Real results for "Scarborough Fair classical": no composer credit, or crossover wording.
    for title, artists in [
        ("Scarborough Fair Tribute", ["Royal Philharmonic Orchestra"]),
        ("Scarborough Fair", ["Classical Guitar"]),
        ("Scarborough Fair (Originally Performed by Simon & Garfunkle) [Orchestral Version]",
         ["Royal Philharmonic Orchestra"]),
    ]:
        r = {"videoId": "x", "title": title, "artists": [{"name": n} for n in artists]}
        assert to_track(r) is None


def test_ambiguous_surname_prefix_not_guessed():
    assert wid("Bach: Something", "Random Pianist") is None
    assert wid("Fauré: Élégie, Op. 24", "Random Cellist").composer == "Gabriel Fauré"


# Duplicates found in a live run (2026-11-30).
def test_mislabelled_catalogue_and_tempo_after_comma():
    a = wid("Liszt: Consolation No. 3 in D-Flat Major, S. 142", "Fujiko Hemming", "Franz Liszt")
    b = wid("Consolations, S. 172: No. 3, Lento placido", "Khatia Buniatishvili", "Franz Liszt")
    c = wid("Consolation No. 3 in D-Flat Major, S. 172/3", "Vladimir Horowitz", "Franz Liszt")
    d = wid("Liebestraum No. 3 in A-Flat Major, S. 541", "Vladimir Horowitz", "Franz Liszt")
    assert same_work(a, b) and same_work(a, c)
    assert not same_work(a, d)


def test_movement_title_uses_album_catalogue():
    vigil = work_id('All-Night Vigil, Op. 37 "Vespers": No. 11, My Soul Doth Magnify the Lord',
                    ["SWR Vokalensemble", "Sergei Rachmaninoff"])
    movement = work_id("Come, Let us worship", ["Alexander Sveshnikov", "Sergei Rachmaninoff"], "Vespers, Op. 37")
    assert same_work(vigil, movement)


def test_unnumbered_alternate_title():
    a = wid("Poulenc: Sextet for Piano, Flute, Oboe, Clarinet, Bassoon & Horn, FP 100: I. Allegro vivace",
            "The Nash Ensemble", "Francis Poulenc")
    b = wid("Sextet for Piano and Wind Instruments (Sextuor pour piano at les instruments a vent) - Divertissement",
            "Pražské dechové kvinteto", "Francis Poulenc")
    assert same_work(a, b)


def test_second_live_run_duplicates():
    smetana = "Bedřich Smetana"
    assert same_work(
        wid('Smetana: String Quartet No. 1 in E minor "From my Life" - 1. Allegro vivo appassionato', smetana),
        wid('Smetana: String Quartet No. 1 in E Minor, JB 1:105 "From My Life": I. Allegro vivo appassionato', smetana),
    )
    monteverdi = "Claudio Monteverdi"
    assert same_work(
        wid("Vespers of 1610, Magnificat (Low): Fecit potentiam", monteverdi),
        wid("Monteverdi: Vespers of 1610, SV 206: VI. Psalm 121. Laetatus sum", monteverdi),
    )
    berlioz = "Hector Berlioz"
    assert same_work(
        wid("Les nuits d'été, Op. 7, H 81: I. Villanelle", berlioz),
        wid("Berlioz: Les nuits d'été, H. 81b: Le spectre de la rose, H. 83b", berlioz),
    )
    liszt = "Franz Liszt"
    assert same_work(wid("Franz Liszt： Consolation no.1", liszt), wid("Consolations, S. 172: No. 3, Lento placido", liszt))
    # still distinct
    assert not same_work(wid("Mahler: Symphony No. 3: I. Kräftig", "Gustav Mahler"),
                         wid("Mahler: Symphony No. 9: I. Andante comodo", "Gustav Mahler"))
    assert not same_work(wid("Cello Suite No. 1 in G Major, BWV 1007: I. Prélude", "Johann Sebastian Bach"),
                         wid("Cello Suite No. 4 in E-Flat Major, BWV 1010: III. Courante", "Johann Sebastian Bach"))


def test_third_live_run_duplicates():
    poulenc = "Francis Poulenc"
    assert same_work(wid("Flute Sonata, FP 164: I. Allegro malinconico", poulenc),
                     wid("Poulenc: Sonata for Flute and Piano: 1. Allegro malincolico", poulenc))
    kodaly = "Zoltán Kodály"
    assert same_work(wid("Dances of Galánta (1998 Remastered Version)", kodaly), wid("Galanta Dances, Suite", kodaly))
    assert not same_work(wid("Violin Sonata", poulenc), wid("Flute Sonata, FP 164", poulenc))


def test_fourth_live_run_duplicates():
    kodaly = "Zoltán Kodály"
    assert same_work(wid("Kodaly: Tanze Aus Galanta (excerpt)", kodaly), wid("Galanta Dances, Suite", kodaly))
    bartok = "Béla Bartók"
    assert same_work(wid("Bartók: 6 Romanian Folk Dances, BB 68, Sz. 56: I. Stick Dance", bartok),
                     wid("Rumanian Folk Dances for Piano", bartok))
    albeniz = "Isaac Albéniz"
    assert same_work(wid("Albéniz: Suite Iberia, B 47: I. Evocacion", albeniz), wid('"Triana" from Iberia, Book II', albeniz))
    # Different named works by one composer stay different
    tallis = "Thomas Tallis"
    assert not same_work(wid("Tallis: O Lord, in Thee Is All My Trust", tallis), wid("Tallis: Purge Me, O Lord", tallis))
    victoria = "Tomás Luis de Victoria"
    assert not same_work(wid("Victoria: Dum complerentur", victoria), wid("Victoria: Gaudent in Coelis", victoria))


def test_bare_movement_titles_rejected():
    r = {"videoId": "x", "title": "II. Allegro", "artists": [{"name": "Georg Philipp Telemann"}]}
    assert to_track(r) is None


def test_fifth_live_run_duplicates():
    janacek = "Leoš Janáček"
    assert same_work(wid("Janáček: On An Overgrown Path / Book 1 - No. 3, Come with us!", janacek),
                     wid("On The Overgrown Path, Set 1, No.5 Twittering Swallows (Con Moto)", janacek))
    kodaly = "Zoltán Kodály"
    assert same_work(wid("Kodály: Galántai táncok (Dances of Galánta)", kodaly), wid("Galanta Dances, Suite", kodaly))
    bartok = "Béla Bartók"
    assert same_work(wid("Bartók: 6 Romanian Folk Dances, BB 68, Sz. 56: I. Stick Dance", bartok),
                     wid("Bartók: Romanian Folk Dances for Orchestra, Sz. 68", bartok))
    # Unnamed works with different catalogue numbers stay apart
    scarlatti = "Domenico Scarlatti"
    assert not same_work(wid("Keyboard Sonata in B Minor, K. 87", scarlatti), wid("Keyboard Sonata in G major, K.494", scarlatti))
    saint_saens = "Camille Saint-Saëns"
    assert not same_work(wid("Piano Concerto No. 3 in E-Flat Major, Op. 29", saint_saens),
                         wid("Piano Concerto No. 4 in C minor, Op. 44", saint_saens))
    beethoven = "Ludwig van Beethoven"
    assert not same_work(wid("Violin Sonata No. 1 in D Major, Op. 12 No. 1", beethoven),
                         wid('Violin Sonata No. 9 in A Major, Op. 47 "Kreutzer Sonata"', beethoven))
    r = {"videoId": "x", "title": "Respighi: I.    Italiana (anon.)", "artists": [{"name": "Ottorino Respighi"}]}
    assert to_track(r) is None
    r = {"videoId": "x", "title": "Debussy: Suite bergamasque, CD 82: I. Prélude", "artists": [{"name": "Claude Debussy"}]}
    assert to_track(r) is not None


def test_strict_duplicates():
    from ytm_classical.works import WorkIndex, duplicate, find_composer

    # A conductor who also composed isn't the composer when the album names the real one.
    assert find_composer("Rugby, H.67", ["Leonard Bernstein", "New York Philharmonic Orchestra", "Arthur Honegger"],
                         "Hindemith: Symphonic Metamorphoses - Honegger: Pacific 231").name == "Arthur Honegger"
    rugby = [work_id("Rugby, H.67", ["Leonard Bernstein", "New York Philharmonic Orchestra", "Arthur Honegger"],
                     "Honegger: Pacific 231"),
             work_id("Rugby, H. 67: II. Allegro - Allegro vivace", ["Orchestre de la Suisse Romande", "Arthur Honegger"])]
    assert duplicate(*rugby)
    # The same piece filed under the wrong composer: a composer's own catalogue still matches.
    assert duplicate(wid("Clarinet Concerto in A Major, K. 622: II. Adagio", "Joseph Haydn", "Nirdoff Kumidael"),
                     wid("Clarinet Concerto in A Major, K. 622: I. Allegro", "Sabine Meyer", "Wolfgang Amadeus Mozart"))
    # Not duplicates: two pieces of one opus, a shared number in another catalogue, a transcription.
    assert not duplicate(wid("Nocturne in E-Flat Major, Op. 9 No. 2", "Frédéric Chopin"),
                         wid("Nocturne in B-Flat Minor, Op. 9 No. 1", "Frédéric Chopin"))
    assert not duplicate(wid("Keyboard Sonata in F Minor, K. 466", "Domenico Scarlatti"),
                         wid("Piano Concerto No. 20 in D Minor, K. 466: I. Allegro", "Wolfgang Amadeus Mozart"))
    assert "d1" not in catalogue_ids("Concerto à 4 in D Major, TWV 43:D1: I. Allegro")
    assert not duplicate(wid("Concerto in D Major, BWV 972 (After RV 230): III. Allegro", "Johann Sebastian Bach"),
                         wid("Concerto grosso in D, Op. 3/9, RV 230: 2. Larghetto", "Antonio Vivaldi"))
    idx = WorkIndex([rugby[0]])
    assert idx.find(rugby[1]) is rugby[0]
