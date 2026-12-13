# الصور: المصدر والترخيص

كل صورة في `assets/img` من ويكيميديا كومنز، والترخيص مكتوب جنبها. اللي بتبدأ
بـCC BY محتاجة ذكر المصدر (الرابط في الصف).

| الصورة | الترخيص | المصدر |
|---|---|---|
| `bubbles.jpg` | CC BY 2.0 | https://commons.wikimedia.org/wiki/File%3AUnderwater_view_of_cables_and_connections_in_a_tank_showing_activity_with_bubbles_and_dirt.jpg |
| `clouds.jpg` | CC BY 2.0 | https://commons.wikimedia.org/wiki/File%3ACumulonimbus_Clouds.jpg |
| `earth.jpg` | Public domain | https://commons.wikimedia.org/wiki/File%3AAfrica_and_Europe_from_a_Million_Miles_Away.png |
| `hands.jpg` | CC BY 2.0 | https://commons.wikimedia.org/wiki/File%3AA_child%27s_hand_reaches_for_a_glass_filled_with_clear_water%2C_positioned_on_a_kitchen_counter_next_to_a_modern_water_dispenser.jpg |
| `lake.jpg` | CC0 | https://commons.wikimedia.org/wiki/File%3AA_Calm_Rainy_Morning_in_Late_Autumn_at_Browne_Lake_Provincial_Park.JPG |
| `light.jpg` | CC BY 2.0 | https://commons.wikimedia.org/wiki/File%3ASunlight_cracks_through_cloud_cover_in_the_skies_over_Point_Louisa.jpg |
| `moon.jpg` | CC0 | Wikimedia Commons (already in the repo) |
| `pebbles.jpg` | CC0 | https://commons.wikimedia.org/wiki/File%3ABeach-sand-stones-pebbles_%2823959011919%29.jpg |
| `rocks.jpg` | CC0 | https://commons.wikimedia.org/wiki/File%3ARocks_in_sea_Crete.jpg |
| `sand.jpg` | Public domain | https://commons.wikimedia.org/wiki/File%3ARub%27_al_Khali_%28Arabian_Empty_Quarter%29_sand_dunes_imaged_by_Terra_%28EOS_AM-1%29.jpg |
| `sea.jpg` | CC0 | https://commons.wikimedia.org/wiki/File%3ACalm_on_the_Baltic_Sea%2C_Ustka_beach%2C_June_2026.jpg |
| `sky.jpg` | CC BY 4.0 | https://commons.wikimedia.org/wiki/File%3ATrees_rising_out_of_Cheow_Lan_Lake%2C_blue_sky%2C_eternal_summer_in_Surat_Thani_edited.jpg |
| `stars.jpg` | CC0 | https://commons.wikimedia.org/wiki/File%3APurple_starry_sky_%28Unsplash%29.jpg |
| `sun.jpg` | CC0 | https://commons.wikimedia.org/wiki/File%3ASky_Clouds_Sea.jpg |
| `underwater.jpg` | CC BY 4.0 | https://commons.wikimedia.org/wiki/File%3AAmbiance_sous-marine_en_plong%C3%A9e_%28Ifremer_00729-84105_-_37519%29.jpg |
| `water.jpg` | CC BY 2.0 | https://commons.wikimedia.org/wiki/File%3AWater_drop_001.jpg |
| `waves.jpg` | CC BY 2.0 | https://commons.wikimedia.org/wiki/File%3AWaves_Crashing_Against_Rocks_%281090921366%29.jpg |

الاختيار لكل مشهد بالكلمات: `pipeline/topic.py` بيقارن كلام المشهد بكلمات كل
صورة في `library.json`. لتزويد المكتبة: `python tools/fetch_library.py`
(بيرفض أي ترخيص مش حر، وأي صورة مش عمودية أو مربعة تقريبًا).
