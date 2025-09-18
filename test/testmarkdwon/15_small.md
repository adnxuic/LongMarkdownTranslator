# C. Two-particle operators

We now extend the previous results to the case of two- particle operators.

# C-1. Definition

Consider a physical quantity involving two particles, labeled  $q$  and  $q^{\prime}$  .It is associated with an operator  $\widehat{g} (q,q^{\prime})$  acting in the state space of these two particles (the tensor product of the two individual state's spaces). Starting from this binary operator, the easiest way to obtain a symmetric  $N$  - particle operator is to sum all the  $\widehat{g} (q,q^{\prime})$  over all the particles  $q$  and  $q^{\prime}$  , where the two subscripts  $q$  and  $q^{\prime}$  range from 1 to  $N$  . Note, however, that in this sum all the terms where  $q = q^{\prime}$  add up to form a one- particle operator of exactly the same type as those studied in  $\S$  B- 1. Consequently, to obtain a real two- particle operator we shall exclude the terms where  $q = q^{\prime}$  and define:

$$
\widehat{G}^{(N)} = \frac{1}{2}\sum_{q,q^{\prime} = 1;q\neq q^{\prime}}^{N}\widehat{g} (q,q^{\prime}) \tag{C-1}
$$

The factor  $1 / 2$  present in this expression is arbitrary but often handy. If for example the operator describes an interaction energy that is the sum of the contributions of all the distinct pairs of particles,  $\widehat{g} (q,q^{\prime})$  and  $\widehat{g} (q^{\prime},q)$  corresponding to the same pair are equal and appear twice in the sum over  $q$  and  $q^{\prime}$ : the factor  $1 / 2$  avoids counting them twice. Whenever  $\widehat{g} (q,q^{\prime}) = \widehat{g} (q^{\prime},q)$ , it is equivalent to write  $\widehat{G}^{(N)}$  in the form:

$$
\widehat{G}^{(N)} = \sum_{q< q^{\prime}}^{N}\widehat{g} (q,q^{\prime}) \tag{C-2}
$$

As with the one- particle operators, expression (C- 1) defines symmetric operators separately in each physical state's space having a given particle number  $N$ . This definition may be extended to the entire Fock space, which is their direct sum over all  $N$ . This results in a more general operator  $\widehat{G}$ , following the same scheme as for (B- 2):

3Both Pierre Dulong and Alexis Petit were French chemists. Neither is remembered for much else besides this law.

Table 2.1 Heat capacities of some solids at room temperature and pressure.  

<table><tr><td>Material</td><td>C/R</td></tr><tr><td>Aluminum (Al)</td><td>2.91</td></tr><tr><td>Antimony (Sb)</td><td>3.03</td></tr><tr><td>Copper (Cu)</td><td>2.94</td></tr><tr><td>Gold (Au)</td><td>3.05</td></tr><tr><td>Silver (Ag)</td><td>2.99</td></tr><tr><td>Diamond (C)</td><td>0.735</td></tr></table>

1We will almost always be concerned with the heat capacity  $C$  per atom of a material. Multiplying by Avogadro's number gives the molar heat capacity or heat capacity per mole. The specific heat (denoted often as  $c$  rather than  $C$ ) is the heat capacity per unit mass. However, the phrase "specific heat" is also used loosely to describe the molar heat capacity, since they are both intensive quantities (as compared to the total heat capacity which is extensive—i.e., proportional to the amount of mass in the system). We will try to be precise with our language, but one should be aware that frequently things are written in non- precise ways and you are left to figure out what is meant. For example, really we should say  $C_v$  per atom  $= 3k_B / 2$  rather than  $C_v = 3k_B / 2$  per atom, and similarly we should say  $C$  per mole  $= 3R$ . To be more precise I really would have liked to title this chapter "Heat Capacity per Atom of Solids" rather than "Specific Heat of Solids". However, for over a century people have talked about the "Einstein Theory of Specific Heat" and "Debye Theory of Specific Heat", and it would have been almost scandalous to not use this wording.